import json,os
from unittest.mock import patch,MagicMock
from django.core.cache import cache
from django.test import TestCase
from django.contrib.auth.models import User
from .models import StudentNote,StudyEntry,Lesson
from .feeds import jobs
from .web44 import CAT,equations,pages
from bs4 import BeautifulSoup

class ReleaseTests(TestCase):
    def setUp(self):
        cache.clear()
        self.u=User.objects.create_user('observer')
        self.client.force_login(self.u)

    @patch('labs.web44.user_key',return_value='test')
    @patch('labs.web44.urlopen')
    def test_exact_scope(self,fetch,key):
        other=User.objects.create_user('other')
        note=StudentNote.objects.create(owner=self.u,title='same',latex='only my note')
        secret=StudentNote.objects.create(owner=other,title='private',latex='another user')
        StudyEntry.objects.create(owner=self.u,title='same',kind='python',data={'cells':['unselected']})
        items=self.client.post('/physics-ai/',{'action':'sources'}).json()['items']
        self.assertEqual(len(items),2)
        self.assertEqual(self.client.post('/physics-ai/',dict(question='test',items=f'n:{secret.pk}')).status_code,404)
        fetch.assert_not_called()
        fetch.return_value.__enter__.return_value.read.return_value=b'{"output":[{"content":[{"type":"output_text","text":"ok"}]}]}'
        self.client.post('/physics-ai/',dict(question='test',items=f'n:{note.pk}'))
        payload=fetch.call_args.args[0].data.decode()
        self.assertIn('only my note',payload)
        self.assertNotIn('unselected',payload)

    def test_directory(self):
        html=BeautifulSoup(self.client.get('/learn/features/').content,'html.parser')
        links={a.get('href') for a in html.select('li a')}
        keys=set(pages)|set(Lesson.objects.values_list('slug',flat=True))|{'courses/'+k for k in CAT}|{'formulas/'+k for k in equations}
        self.assertEqual(links,{'/learn/'+k+'/' if k else '/' for k in keys})
        for k in ['projectile','courses/'+next(iter(CAT)),'formulas/'+next(iter(equations))]:
            self.assertContains(self.client.get('/learn/'+k+'/'),'/#'+k)

    @patch('labs.feeds.read')
    def test_single_publisher_timeout(self,read):
        def fixture(url,headers):
            if 'LinkedIn' in url:raise TimeoutError()
            self.assertIn('via+Indeed',url)
            return {'data':[dict(job_title='Optics',job_apply_link='https://indeed.com/viewjob?jk=abc')]}
        read.side_effect=fixture
        rows=jobs('key',filters={'query':'physics'})
        self.assertEqual(rows.failures,{'LinkedIn':'timeout'})
        self.assertEqual(rows[0]['source'],'Indeed')

    @patch('labs.reading_room.download')
    def test_recent(self,fetch):
        fetch.side_effect=[TimeoutError(),b'<dl id="articles"><dt><a href="/abs/2401.00123">Paper</a></dt><dd><div class="list-title">Title: Spectra</div></dd></dl>']
        d=self.client.post('/reading-room/',dict(source='arXiv',action='search')).json()
        self.assertEqual(d['items'][0]['title'],'Spectra')
