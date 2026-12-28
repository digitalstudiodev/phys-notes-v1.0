import re
from datetime import timedelta
from django.test import TestCase,Client
from django.core import mail
from django.core.cache import cache
from django.utils.timezone import now
from .accounts import User
from .models import AccountPreferences,EmailChallenge,Profile,StudyEntry,StudentNote,Enrollment
from .courses import CAT


class EmailTests(TestCase):
    email='user@example.com'
    password='study-Physics-392!'

    def setUp(self):
        cache.clear()

    def call(self,action,**fields):
        path='/api/' if action in ['Join','Sign in','SendCode','Logout'] else '/community/'
        return self.client.post(path,dict(action=action,**fields))

    def code(self,purpose,email=None):
        self.assertEqual(self.call('SendCode',purpose=purpose,email=email or self.email).status_code,200)
        return re.search('[0-9]{8}',mail.outbox[-1].body).group()

    def join(self):
        code=self.code('signup')
        with self.captureOnCommitCallbacks(execute=True):
            res=self.call('Join',username='learner',password1=self.password,password2=self.password,email=self.email.upper(),code=code)
        self.assertEqual(res.status_code,200,res.content)
        self.assertIn('Welcome',mail.outbox[-1].subject)
        return User.objects.get(username='learner')

    def test_methods(self):
        self.assertEqual(self.call('Join',username='learner',password1=self.password,password2=self.password).status_code,400)
        user=self.join()
        self.assertEqual(user.email,self.email)
        self.assertEqual(self.call('loginMethod',method='email',currentPassword='wrong').status_code,400)
        self.assertEqual(self.call('loginMethod',method='email',currentPassword=self.password).status_code,200)
        self.call('Logout')
        self.assertEqual(self.call('Sign in',username=user.username,password=self.password).status_code,403)
        self.assertEqual(self.call('Sign in',method='email',email=self.email,password=self.password).status_code,200)
        self.call('loginMethod',method='token',currentPassword=self.password)
        self.call('Logout')
        self.assertEqual(self.call('Sign in',method='email',email=self.email,password=self.password).status_code,403)
        code=self.code('login')
        data=dict(method='token',email=self.email,code=code)
        self.assertEqual(Client().post('/api/',dict(action='Sign in',**data)).status_code,403)
        self.assertEqual(self.call('Sign in',**data).status_code,200)
        self.call('Logout')
        self.assertEqual(self.call('Sign in',**data).status_code,403)

    def test_limits(self):
        self.join()
        self.call('loginMethod',method='token',currentPassword=self.password)
        self.call('Logout')
        code=self.code('login')
        self.assertEqual(self.call('SendCode',purpose='login',email=self.email).status_code,429)
        for _ in range(5):self.call('Sign in',method='token',email=self.email,code='invalid')
        self.assertEqual(self.call('Sign in',method='token',email=self.email,code=code).status_code,403)
        EmailChallenge.objects.update(issued=now()-timedelta(minutes=11),attempts=0)
        self.assertEqual(self.call('Sign in',method='token',email=self.email,code=code).status_code,403)

    def test_change(self):
        self.join()
        new='student@example.org'
        fields=dict(name='Student',email=new,currentPassword=self.password)
        self.assertEqual(self.call('updateAccount',**fields).status_code,400)
        self.assertEqual(self.call('updateAccount',**fields,code=self.code('change',new)).json()['email'],new)
        self.assertTrue(self.call('settings').json()['verified'])

    def test_events(self):
        u=self.join()
        other=User.objects.create_user('other',email='other@example.com')
        AccountPreferences.objects.create(user=other,verified_email=other.email)
        p=Profile.objects.create(user=other,name='Other',public=True)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            for _ in range(2):
                self.client.post('/courses/',dict(action='enroll',course=next(iter(CAT))))
                self.call('follow',id=p.pk)
            for kind in ['python','experiment','homework']:
                row=StudyEntry.objects.create(owner=u,kind=kind,title='Private')
                row.save()
            StudentNote.objects.create(owner=u,title='A note')
        self.assertEqual(len(mail.outbox),7,[m.subject for m in mail.outbox])
        self.assertEqual(sum(m.to==[other.email] for m in mail.outbox),1)
        self.call('notifications',python='1')
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            for kind in ['python','experiment']:
                StudyEntry.objects.create(owner=u,kind=kind,title='Private')
        self.assertEqual(len(mail.outbox),1)
        self.assertIn('Python',mail.outbox[0].subject)
