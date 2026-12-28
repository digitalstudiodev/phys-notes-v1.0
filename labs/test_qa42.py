import json
import re
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.cache import cache
from .models import Discussion, DiscussionReport
from .accounts import AccountPreferences
from django.core import mail


class DiscussionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.a=get_user_model().objects.create_user('alice')
        self.b=get_user_model().objects.create_user('bob')
        self.client.force_login(self.a)
        self.root=self.call('ask',topic='Waves & optics',title='Why does light bend?',body='At a boundary').json()['id']

    def call(self,action,**data):
        return self.client.post('/discussion/',dict(action=action,**data))

    def test_vote(self):
        self.assertEqual(self.call('vote',id=self.root,value=1).status_code,403)
        self.client.force_login(self.b)
        for value in (1,1,-1,0):
            self.assertEqual(self.call('vote',id=self.root,value=value).json()['score'],value)
        self.assertEqual(self.call('vote',id=self.root,value=3).status_code,400)
        self.call('vote',id=self.root,value=1)
        self.client.logout()
        item=self.call('list',sort='top',q='light').json()['items'][0]
        self.assertEqual((item['score'],item['mine']),(1,0))
        self.assertEqual(self.call('reply',id=self.root,body='test').status_code,403)
        self.assertEqual(self.call('ask',body='text').status_code,403)

    def test_thread(self):
        self.client.force_login(self.b)
        pk=self.call('reply',id=self.root,body='Refraction').json()['id']
        self.client.force_login(self.a)
        self.call('reply',id=pk,body='How about diffraction?')
        self.assertEqual(self.call('vote',id=pk,value=1).json()['score'],1)
        self.assertEqual(self.call('list').json()['items'][0]['replies'],2)
        self.assertFalse(self.call('list',sort='open').json()['items'])
        for i in range(2):
            self.call('report',id=pk,reason='Check claim')
        self.assertEqual(DiscussionReport.objects.count(),1)
        self.assertEqual(self.client.get('/admin/labs/discussion/').status_code,302)
        Discussion.objects.filter(pk=pk).update(hidden=True)
        result=self.call('thread',id=self.root)
        self.assertNotContains(result,'Refraction')
        self.assertContains(result,'diffraction')
        Discussion.objects.filter(pk=self.root).update(locked=True)
        self.assertEqual(self.call('reply',id=self.root,body='locked').status_code,403)
        Discussion.objects.filter(pk=self.root).update(hidden=True)
        self.assertEqual(self.call('thread',id=self.root).status_code,404)
        self.assertEqual(self.call('list').json()['count'],0)

    def test_moderation(self):
        admin=get_user_model().objects.create_superuser('admin','admin@example.org','pw')
        self.client.force_login(admin)
        for path in ('discussion','discussionreport'):
            self.assertEqual(self.client.get('/admin/labs/'+path+'/').status_code,200)
        self.client.post('/admin/labs/discussion/',{'action':'lock_questions','_selected_action':self.root})
        self.assertTrue(Discussion.objects.get(pk=self.root).locked)

    def test_names(self):
        html=self.client.get('/').content.decode()
        data=json.loads(re.search('^const atlas13=(.*)',html,re.M)[1])
        self.assertEqual(len({r[2].strip().casefold() for r in data}),912)
        self.assertNotIn('name="method"',html.split('function auth(join')[1].split('async function forum42')[0])

    def test_saved_method(self):
        self.a.set_password('my-example-phrase')
        self.a.email='alice@example.org'
        self.a.save()
        pref=AccountPreferences.objects.create(user=self.a,login_method='email',verified_email=self.a.email)
        self.client.logout()
        def signin(ident,secret):
            return self.client.post('/api/',dict(action='Sign in',identifier=ident,password=secret,method='username'))
        self.assertEqual(signin('alice','my-example-phrase').status_code,403)
        self.assertEqual(signin(self.a.email,'my-example-phrase').status_code,200)
        self.client.logout()
        pref.login_method='token'
        pref.save()
        self.assertEqual(signin(self.a.email,'my-example-phrase').status_code,403)
        self.client.post('/api/',dict(action='SendCode',email=self.a.email,purpose='login'))
        self.assertEqual(signin(self.a.email,re.search(r'\d{8}',mail.outbox[-1].body)[0]).status_code,200)

    def test_studio_diagnostics(self):
        admin=get_user_model().objects.create_superuser('operator','admin@example.org','pw')
        self.client.force_login(admin)
        res=self.client.post('/admin/',{'diagnostic':'smtp'})
        self.assertContains(res,'Backend opened. No message sent.')
        self.assertEqual(len(mail.outbox),0)
