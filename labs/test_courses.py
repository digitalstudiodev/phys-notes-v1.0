import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
from django.contrib.auth import get_user_model
from django.test import TestCase
from .courses import CAT,BANK,AWARDS
from .models import Enrollment,Lesson,StudyEntry,Credential
from .management.commands.sync_courses import ingest


class CourseTests(TestCase):
    def setUp(self):
        self.u=get_user_model().objects.create_user('student')
        self.client.force_login(self.u)
        self.key='8-01sc'

    def post(self,action,**kw):
        return self.client.post('/courses/',dict(action=action,course=self.key,**kw))

    def test_catalog(self):
        self.assertEqual([sum(c['phase']==i for c in CAT.values()) for i in range(1,5)],[6,83,0,0])
        self.assertEqual(len(BANK),8)
        for k,items in BANK.items():
            self.assertEqual(len(items),4)
            if k not in CAT:continue
            for m in CAT[k]['modules']:
                self.assertTrue(m['resources'])
                self.assertTrue(Lesson.objects.filter(pk=m['lab']).exists())
        self.key='not-in-catalog'
        self.assertEqual(self.post('enroll').status_code,400)

    @patch('labs.courses.pool',return_value={'Newton quiz':['A','B','C','D']})
    def test_path(self,pool):
        self.assertEqual(self.post('state').status_code,403)
        self.post('enroll')
        self.assertEqual(self.post('earn',award=AWARDS[0]).status_code,400)
        for i,m in enumerate(CAT[self.key]['modules']):
            for part in ['guide',*range(len(m['resources']))]:
                self.assertEqual(self.post('mark',module=i,part=part,value='completed').status_code,200)
            q=self.post('question',module=i).json()
            self.assertEqual(len(q['questions']),2)
            ans=dict(module=i,token=q['token'],answer0=q['questions'][0]['choices'].index(BANK[self.key][i][1][0]),answer1=q['questions'][1]['choices'].index('A'))
            self.assertTrue(all(self.post('grade',**ans).json()['correct']))
            self.assertEqual(self.post('grade',**ans).status_code,400)
        self.assertEqual(self.post('earn',award=AWARDS[0]).status_code,400)
        for kind,data in [('homework',{'Problems':'Range','My solutions':'45 degrees'}),('experiment',{'Research question':'Range','Measurements':'1 meter','Conclusion':'maximum'}),('python',{'cells':json.dumps([{'kind':'code','text':'print(2 ** 10 + 10)'}])})]:
            x=self.client.post('/study/',dict(action='save',courseKey=self.key,kind=kind,title='Range',data=json.dumps(data))).json()
            self.assertEqual(self.post('submit',entry=x['id']).status_code,200)
        self.assertEqual(self.post('earn',award=AWARDS[0]).status_code,400)
        for m in CAT[self.key]['modules']:
            StudyEntry.objects.create(owner=self.u,kind='attempt',lab=m['lab'],data={'stage':'Final','score':'4/5'})
        self.assertEqual(self.post('earn',award=AWARDS[0]).status_code,200)
        self.assertEqual(self.post('earn',award=AWARDS[1]).status_code,400)
        for i,j,kind,title in self.post('state').json()['missing']:
            StudyEntry.objects.create(owner=self.u,course_id26=self.key,kind=kind,submitted=True,data={'Problems':'Range','My solutions':'45 degrees','Research question':'Range','Measurements':'1 meter','Conclusion':'maximum','assignment33':f'{i}/{j}'})
        self.assertEqual(self.post('earn',award=AWARDS[1]).status_code,200)
        self.assertEqual(self.post('project',report='Study results '*20,reviewed=True).status_code,200)
        self.assertEqual(self.post('earn',award=AWARDS[2]).status_code,400)
        from .models import Capstone
        Capstone.objects.update(reviewed=True,question=3,analysis=3,interpretation=3)
        self.assertEqual(self.post('earn',award=AWARDS[2]).status_code,200)
        self.assertEqual(Credential.objects.count(),3)
        url='/verify/'+str(Credential.objects.first().token)+'/'
        self.assertContains(self.client.get(url),'Classical Mechanics')
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code,404)
        self.client.force_login(self.u)
        self.client.post('/community/',dict(action='profile',name='Ada',public='1'))
        self.post('share',award=Credential.objects.first().award,show=1)
        self.client.logout()
        self.assertContains(self.client.get(url),'Ada')

    def test_private(self):
        self.post('enroll')
        other=get_user_model().objects.create_user('other')
        self.client.force_login(other)
        self.assertEqual(self.post('state').status_code,403)
        self.assertEqual(self.client.post('/my-notes/',dict(action='save',courseKey=self.key,title='No',course='A',latex='x')).status_code,403)
        self.post('enroll')
        x=StudyEntry.objects.create(kind='homework',owner=self.u,course_id26=self.key,title='Test')
        self.assertEqual(self.post('submit',entry=x.pk).status_code,400)

    def test_package(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            with ZipFile(folder/'a.zip','w') as f:
                f.writestr('pages/unit/index.html','<main>Read this<script>evil</script></main>')
                f.writestr('../unsafe.py','bad')
                f.writestr('data.csv','x,y')
            self.assertEqual(ingest(folder/'a.zip',folder),2)
            manifest=json.loads((folder/'index.json').read_text())
            self.assertIn('Read this',[(folder/k).read_text() for k in manifest])
