from django.test import TestCase
from django.contrib.auth import get_user_model
from .models import StudyEntry,Lesson,Enrollment
from .courses import CAT
from unittest.mock import patch,MagicMock
from django.core.files.uploadedfile import SimpleUploadedFile
import json,os
from cryptography.fernet import Fernet
class StudioTests(TestCase):
    def setUp(self):
        self.u=get_user_model().objects.create_user('one')
        self.v=get_user_model().objects.create_user('two')
        self.client.force_login(self.u)
    def send(self,action,**kw):return self.client.post('/studio27/',dict(action=action,**kw))
    def test_gate(self):
        k=Lesson.objects.first().pk
        for user in [self.u,self.v]:
            self.client.force_login(user)
            self.assertEqual(self.send('observe',key=k).status_code,403)
            self.assertEqual(self.client.post('/api/',dict(action='write',key=k,notes='My result')).status_code,200)
            self.assertEqual(self.send('observe',key=k).status_code,403)
            StudyEntry.objects.create(owner=user,kind='attempt',lab=k,data={'stage':'Final','score':'2/5'})
            if user==self.u:self.assertEqual(len(self.send('share',key=k).json()['rows']),1)
            else:self.assertEqual(self.send('observe',key=k).json()['rows'][0]['name'],'one')
    def test_discussion(self):
        k=next(iter(CAT))
        self.assertEqual(self.send('discussion',key=k).status_code,403)
        self.client.post('/courses/',dict(action='enroll',course=k))
        self.assertEqual(self.client.post('/courses/',dict(action='mark',course=k,module='1',part='guide',value='completed')).status_code,200)
        self.assertEqual(len(self.send('discussion',key=k,text='How?').json()['rows']),1)
        self.client.force_login(self.v)
        self.assertEqual(self.send('discussion',key=k).status_code,403)
    @patch.dict(os.environ,OPENAI_API_KEY='unused',PHYS_NOTES_VAULT_KEY=Fernet.generate_key().decode())
    @patch('labs.studio27.urlopen')
    def test_solver(self,url):
        from .models import AccountPreferences
        self.assertEqual(self.send('solve',q='hello').status_code,403)
        secret='sk-'+'x'*30
        def update(**kw):return self.client.post('/community/',dict(action='updateKey',**kw))
        self.assertTrue(update(apiKey=secret).json()['saved'])
        self.assertNotIn(secret,AccountPreferences.objects.get(user=self.u).encrypted_key)
        self.client.force_login(self.v)
        self.assertEqual(self.send('solve',q='example').status_code,403)
        url.assert_not_called()
        self.client.force_login(self.u)
        secret='sk-'+'z'*30
        self.assertNotIn(secret,update(apiKey=secret).content.decode())
        url.return_value.__enter__.return_value.read.return_value=json.dumps({'output':[{'content':[{'type':'output_text','text':'solution'}]}]})
        self.assertEqual(self.send('solve',file=SimpleUploadedFile('a.pdf',b'%PDF-1.4')).json()['answer'],'solution')
        self.assertEqual(url.call_args.args[0].get_header('Authorization'),'Bearer '+secret)
        self.assertFalse(update(remove=1).json()['saved'])
        self.assertEqual(self.send('solve',q='hello').status_code,403)

    def test_settings_privacy(self):
        import io
        from PIL import Image
        stream=io.BytesIO()
        Image.new('RGB',(100,100)).save(stream,format='PNG')
        def call(action,**kw):return self.client.post('/community/',dict(action=action,**kw))
        call('profile',name='Ada',public='1')
        self.assertEqual(call('updateAccount',name='Ada',email='oops').status_code,400)
        self.u.email='ada@example.com'
        self.u.save(update_fields=['email'])
        fields=dict(name='Ada',email='ada@example.com',phone='+12025550124',headline='Physics')
        r=call('updateAccount',photo=SimpleUploadedFile('pic.png',stream.getvalue()),**fields)
        self.assertTrue(r.json()['photo'].startswith('data:image/jpeg;base64,'))
        self.assertEqual(call('settings').json()['email'],fields['email'])
        self.client.force_login(self.v)
        from .models import Profile
        from .community import profile_card
        card=profile_card(Profile.objects.get(user=self.u),None)
        for key in ['phone','email','encrypted_key']:self.assertNotIn(key,card)
        self.assertFalse(call('settings').json()['phone'])
        self.client.force_login(self.u)
        self.assertFalse(call('updateAccount',removePhoto='1',**fields).json()['photo'])
    @patch('labs.courses.pool',return_value={'What is mechanics?':['Correct','B','C','D']})
    def test_extended_quiz(self,pool):
        from .courses import EXTRACT
        self.assertEqual(sum(len(x) for x in EXTRACT.values()),687)
        k=next(k for k,c in CAT.items() if len(c['modules'])>4 and 'Mechanics' in c['title'])
        def call(a,**kw):return self.client.post('/courses/',dict(action=a,course=k,module=4,**kw))
        call('enroll')
        q=call('question').json()
        self.assertEqual(len(q['questions']),2)
        token,correct=Enrollment.objects.get(owner=self.u,course=k).pending['4']
        self.assertTrue(all(call('grade',token=token,answer0=correct[0],answer1=correct[1]).json()['correct']))
        self.assertTrue(call('state').json()['checks']['4'])
        self.assertEqual(call('grade',token=token).status_code,400)

    def test_inline_pdf(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        key=next(iter(CAT))
        with TemporaryDirectory() as tmp,self.settings(COURSE_ROOT=Path(tmp)):
            folder=Path(tmp)/key
            folder.mkdir()
            (folder/'index.json').write_text('{"abc":"a.pdf"}')
            (folder/'abc').write_bytes(b'%PDF-1.4')
            response=self.client.get('/materials/'+key+'/abc/?view=1')
            self.assertEqual(response['Content-Type'],'application/pdf')
            self.assertEqual(response['X-Frame-Options'],'SAMEORIGIN')
            response.close()
