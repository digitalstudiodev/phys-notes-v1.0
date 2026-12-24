from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from labs.models import Feedback, Resume


def file():
    return SimpleUploadedFile('practice.pdf',b'%PDF-1.4\ntest\n%%EOF',content_type='application/pdf')


class Reviews(TestCase):
    def setUp(self):
        self.owner,self.peer,self.other=[get_user_model().objects.create_user(n) for n in ('A','B','C')]
        self.client.force_login(self.owner)

    def request(self,action,**values):
        return self.client.post('/reviews/',dict(action=action,**values))

    def test_invitation_and_feedback(self):
        pk=self.request('create',pdf=file(),title='CV').json()['id']
        path=f'/documents/resume/{pk}/'
        self.assertEqual(self.request('comment',id=pk,body='self').status_code,409)
        self.assertEqual(self.request('invite',id=pk,username='B').status_code,200)
        self.client.force_login(self.other)
        self.assertEqual(self.request('list').json()['rows'],[])
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.request('comment',id=pk,body='secret').status_code,409)
        self.client.force_login(self.peer)
        self.assertEqual(self.client.get(path).status_code,200)
        self.assertTrue(self.request('list').json()['rows'][0]['invitation'])
        self.assertEqual(self.request('comment',id=pk,body='add units').status_code,200)
        self.assertNotContains(self.request('list'),'add units')
        self.assertEqual(self.request('delete',id=pk).status_code,404)
        self.client.force_login(self.owner)
        self.assertContains(self.request('list'),'add units')
        self.request('close',id=pk)
        self.client.force_login(self.peer)
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.request('comment',id=pk,body='late').status_code,409)

    def test_community_limit(self):
        pk=self.request('create',pdf=file(),title='CV',community='1').json()['id']
        self.client.force_login(self.other)
        for _ in range(9):
            self.assertEqual(self.request('comment',id=pk,body='secret').status_code,200)
        self.client.force_login(self.peer)
        self.assertNotContains(self.request('list'),'secret')
        self.assertEqual(self.request('comment',id=pk,body='ten').status_code,200)
        self.assertEqual(self.request('comment',id=pk,body='eleven').status_code,409)
        self.assertEqual(Feedback.objects.count(),10)
        self.assertEqual(Resume.objects.get().comment_count,10)
        self.client.force_login(self.owner)
        self.request('delete',id=pk)
        self.assertFalse(Feedback.objects.exists())

    def test_bad_file(self):
        self.assertEqual(self.request('create',pdf=SimpleUploadedFile('a.pdf',b'bad'),title='test').status_code,400)
        self.client.logout()
        self.assertEqual(self.request('list').status_code,403)

    def test_homework(self):
        data=dict(action='save',kind='homework',lab='',title='General set',data='{}')
        pk=self.client.post('/study/',dict(data,pdf=file())).json()['id']
        path=f'/documents/homework/{pk}/'
        self.assertEqual(self.client.get(path).status_code,200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.client.post('/study/',dict(data,pdf=file(),id=pk)).status_code,404)
        self.client.force_login(self.owner)
        self.client.post('/study/',dict(data,id=pk,remove_pdf='1'))
        self.assertEqual(self.client.get(path).status_code,404)

    def test_routes_retired(self):
        for path in ('/sessions/','/stripe/webhook/','/google/connect/','/google/callback/'):
            self.assertEqual(self.client.get(path).status_code,404)
