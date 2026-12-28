import json
from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase
from .models import LibraryItem, StudyEntry, StudentNote, LibraryAccess
from . import trends45


class StudioTests(TestCase):
    def setUp(self):
        self.u=User.objects.create_user('owner')
        self.b=User.objects.create_user('reader')
        self.folder=LibraryItem.objects.create(owner=self.u,name='Measurements')
        self.client.force_login(self.u)

    def post(self,action,**data):
        return self.client.post('/folder-studio/',dict(action=action,folder=self.folder.pk,**data))

    @patch('labs.studio45.user_key',return_value='test')
    @patch('labs.studio45.generate',return_value='Ada: Explore [1]\nLeo: Measure [2]')
    def test_studio(self,make,key):
        entries=[StudyEntry.objects.create(kind=k,title=k,owner=self.u,data={'body':'measurement'}) for k in ('homework','experiment','python')]
        note=StudentNote.objects.create(owner=self.u,title='Theory',latex='E = hf')
        other=StudentNote.objects.create(owner=self.b,title='Hidden',latex='Secret')
        ids=['s'+str(e.pk) for e in entries]+['n'+str(note.pk)]
        self.assertEqual(self.post('link',links='n'+str(other.pk)).status_code,400)
        self.assertEqual(self.post('link',links=','.join(ids)).json()['links'],ids)
        d=self.post('generate',kind='Podcast',parts=json.dumps(dict.fromkeys(ids,'bad'))).json()
        self.assertEqual(make.call_args.args[-1][-1]['text'],'E = hf')
        self.assertEqual(len(d['outputs'][0]['sources']),4)
        self.assertEqual(self.post('delete',id=d['outputs'][0]['id']).json()['outputs'],[])
        self.client.force_login(self.b)
        self.assertEqual(self.post('list').status_code,404)

    @patch('labs.trends45.config',return_value=('rapidapi','dummy'))
    @patch('labs.trends45.jobs')
    def test_daily(self,fetch,config):
        fetch.return_value=[dict(url='https://www.indeed.com/viewjob?jk=abcdef',title='Scientist',company='Physics')]
        trends45.refresh()
        trends45.refresh()
        self.assertEqual(fetch.call_count,len(trends45.AREAS))
        d=self.client.get('/market-trends/').json()
        self.assertEqual(len(d['items']),1)
        self.assertEqual(len(d['items'][0]['areas']),len(trends45.AREAS))
        self.assertEqual(d['areas'][0]['count'],1)
