import json,time,os
from unittest.mock import patch
from django.test import TestCase
from django.contrib.auth.models import User
from cryptography.fernet import Fernet
from .factors import totp
from .models import StudentNote,PhysicsThread
from .web44 import context

class UpgradeTests(TestCase):
    def setUp(self):
        self.u=User.objects.create_user('zara',password='password-test')
        self.client.force_login(self.u)

    def test_search(self):
        self.assertContains(self.client.get('/sitemap.xml'),'/learn/projectile/')
        self.assertContains(self.client.get('/learn/projectile/'),'Projectile motion')
        self.assertNotContains(self.client.get('/sitemap.xml'),'/admin/')
        self.assertContains(self.client.get('/'),'application/ld+json')

    def test_privacy(self):
        other=User.objects.create_user('guest')
        StudentNote.objects.create(owner=other,title='Other user')
        thread=PhysicsThread.objects.create(owner=other,title='Other chat')
        self.assertEqual(list(context(self.u)),[])
        self.assertEqual(self.client.post('/physics-ai/',{'id':thread.pk}).status_code,404)
        r=self.client.post('/support/',dict(action='post',title='Problem',body='Broken',status='Resolved'))
        self.assertEqual(r.json()['items'][0]['status'],'Reported')

    @patch.dict(os.environ,PHYS_NOTES_VAULT_KEY=Fernet.generate_key().decode())
    def test_factor(self):
        def call(action,**d):return self.client.post('/factor/',dict(action=action,**d))
        secret=call('begin',method='app',password='password-test').json()['secret']
        t=int(time.time())//30
        code=totp(secret,t)
        self.assertIn('recovery',call('enable',code=code).json())
        self.client.logout()
        response=self.client.post('/api/',dict(action='Sign in',username='zara',password='password-test'))
        self.assertEqual(response.json()['factor'],'app')
        self.assertNotIn('_auth_user_id',self.client.session)
        self.assertEqual(call('confirm',code=code).status_code,403)
        self.assertTrue(call('confirm',code=totp(secret,t+1)).json()['ok'])
        self.assertIn('_auth_user_id',self.client.session)

    @patch('labs.feeds.read',return_value={'data':[]})
    def test_jobs(self,read):
        from .feeds import jobs
        jobs('test','rapidapi',dict(query='optics in NJ',page=2))
        self.assertIn('page=2',read.call_args.args[0])
