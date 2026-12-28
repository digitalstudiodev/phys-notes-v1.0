from django.test import TestCase, Client

class LibraryTests(TestCase):
    def test_notebook(self):
        c=Client(enforce_csrf_checks=True)
        self.assertContains(c.get('/'),'Phys Notes')
        def send(action,**data):
            return c.post('/api/',dict(action=action,**data),HTTP_X_CSRFTOKEN=c.cookies['csrftoken'].value)
        self.assertEqual(c.post('/api/',{'action':'Join'}).status_code,403)
        self.assertFalse(send('state').json()['name'])
        self.assertEqual(send('write',key='gas').status_code,403)
        pw='example-Physics-4982'
        for name in ('studentA','studentB'):
            from django.core import mail
            import re
            email=name+'@example.com'
            send('SendCode',purpose='signup',email=email)
            code=re.search(r'[0-9]{8}',mail.outbox[-1].body).group()
            self.assertEqual(send('Join',username=name,email=email,code=code,password1=pw,password2=pw).json()['records'],{})
            send('write',key='gas',saved='1',notes=name)
            send('write',key='gas',score='2')
            send('Logout')
        result=send('Sign in',username='studentA',password=pw).json()
        self.assertEqual(result['records']['gas'],dict(notes='studentA',saved='1',score='2'))

from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from .resources import parse_feed

class ResourceTests(TestCase):
    def setUp(self):
        self.a=get_user_model().objects.create_user('alpha')
        self.b=get_user_model().objects.create_user('bravo')
        self.client.force_login(self.a)

    def test_notes(self):
        self.assertEqual(self.client.get('/college/').json()['entries'],[])
        self.assertNotContains(self.client.get('/'),'app.notion.com')
        self.a.is_superuser=True
        self.a.save()
        self.assertEqual(self.client.get('/college/').json()['entries'],[])

    def test_feed(self):
        raw=b'<rss><channel><item><title>Physics</title><link>https://phys.org/news/test</link></item><item><title>X</title><link>javascript:alert(0)</link></item></channel></rss>'
        self.assertEqual(len(parse_feed(raw)),1)
        cache.clear()
        with patch('labs.resources.urlopen') as get:
            get.return_value.__enter__.return_value.read.return_value=raw
            self.assertEqual(self.client.get('/articles/').json()['items'][0]['title'],'Physics')
            self.client.get('/articles/')
            get.assert_called_once()
        cache.clear()
        with patch('labs.resources.urlopen',side_effect=TimeoutError):
            self.assertTrue(self.client.get('/articles/').json()['stale'])

