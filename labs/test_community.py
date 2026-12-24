import io
import json
import re
import zipfile
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from .models import StudyEntry


class CommunityTests(TestCase):
    def setUp(self):
        self.a,self.b,self.c=[get_user_model().objects.create_user(n) for n in ['author','peer','mentor']]
        self.client.force_login(self.a)

    def call(self,action,**args):
        return self.client.post('/community/',dict(action=action,**args))

    def identity(self,**args):
        self.assertEqual(self.call('profile',name='Ada',**args).status_code,200)
        return self.call('mine').json()['profile']['id']

    def test_visibility(self):
        pid=self.identity()
        self.assertEqual(self.call('browse').json()['profiles'],[])
        self.assertEqual(self.call('view',id=pid).status_code,404)
        self.assertEqual(self.call('profile',name='Ada',mentor=1).status_code,400)
        self.identity(public=1,headline='Physics student')
        self.client.logout()
        self.assertContains(self.call('view',id=pid),'Physics student')
        self.assertEqual(self.call('follow',id=pid).status_code,403)
        self.assertEqual(self.call('mine').status_code,403)

    def test_follow_and_mentor(self):
        pid=self.identity(public=1,mentor=1)
        self.assertEqual(self.call('follow',id=pid).status_code,404)
        self.client.force_login(self.b)
        self.identity(seeking=1)
        self.call('follow',id=pid)
        self.call('follow',id=pid)
        self.assertEqual(self.call('view',id=pid).json()['profile']['followers'],1)
        self.call('unfollow',id=pid)
        self.assertEqual(self.call('view',id=pid).json()['profile']['followers'],0)
        self.assertEqual(self.call('request',id=pid,goal='Learn optics').status_code,200)
        pair=self.call('mine').json()['pairs'][0]['id']
        self.assertEqual(self.call('accept',id=pair).status_code,403)
        self.client.force_login(self.c)
        self.assertEqual(self.call('end',id=pair).status_code,404)
        self.client.force_login(self.a)
        self.call('accept',id=pair)
        self.assertTrue(self.call('mine').json()['pairs'][0]['accepted'])
        self.identity(public=1)
        self.assertFalse(self.call('mine').json()['pairs'])

    def test_publication_snapshot(self):
        pid=self.identity(public=1)
        for kind,field in [('homework','My solutions'),('experiment','Conclusion')]:
            e=StudyEntry.objects.create(owner=self.a,kind=kind,title=kind,data={
                field:'Public answer','Feedback & corrections':'secret','filetext':'secret','pdfName':'secret'})
            version=self.client.post('/study/',{'action':'list'}).json()['items'][0]['updated']
            self.assertEqual(self.call('publish',id=e.pk,version=version).status_code,200)
            e.data[field]='draft only';e.save()
            self.assertEqual(self.call('publish',id=e.pk,version=version).status_code,409)
            self.client.logout()
            r=self.call('view',id=pid)
            self.assertContains(r,'Public answer')
            self.assertNotContains(r,'secret')
            self.assertNotContains(r,'draft only')
            self.client.force_login(self.b)
            self.assertEqual(self.call('withdraw',id=e.pk).status_code,404)
            self.client.force_login(self.a)
            self.call('withdraw',id=e.pk)
            self.assertFalse(self.call('view',id=pid).json()['work'])

    def test_private_uploads(self):
        memory=io.BytesIO()
        with zipfile.ZipFile(memory,'w') as z:
            z.writestr('[Content_Types].xml','<Types xmlns="urn:opc"><Override ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
            z.writestr('word/document.xml','<w:document xmlns:w="urn:w"><w:body/></w:document>')
        for record in [dict(latex=r'$x^2$'),dict(document=SimpleUploadedFile('hw.pdf',b'%PDF-1.4\n%%EOF')),
                       dict(document=SimpleUploadedFile('notes.docx',memory.getvalue()))]:
            r=self.client.post('/my-notes/',dict(action='save',title='Notes',course='Optics',**record))
            self.assertEqual(r.status_code,200)
            url='/my-notes/%s/'%r.json()['id']
            self.assertEqual(self.client.get(url).status_code,200)
            self.client.force_login(self.b)
            self.assertEqual(self.client.get(url).status_code,404)
            self.assertEqual(self.client.post('/my-notes/',dict(action='list')).json()['notes'],[])
            self.client.force_login(self.a)

    def test_note_formats(self):
        for name in ['file.png','fake.docx','bad.pdf','file.exe']:
            r=self.client.post('/my-notes/',dict(action='save',title='t',course='c',document=SimpleUploadedFile(name,b'invalid')))
            self.assertEqual(r.status_code,400)

    def test_lab_resources(self):
        html=self.client.get('/').content.decode()
        links=json.loads(re.search(r'^const labFrames=(.*)$',html,re.M)[1])
        self.assertEqual(set(links),{x['slug'] for x in self.client.get('/catalog/').json()['lessons']})
        for pages in links.values():
            self.assertEqual(len(pages),1)
            self.assertTrue(pages[0].startswith('https://hyperphysics.phy-astr.gsu.edu/'))
        self.assertIn("go('calculators/'+l.id",html)
        for host in ('omnicalculator.com','physicscalcs.com','physicsfundamentals.org'):
            self.assertNotIn(host,html)

    def test_profile_documents(self):
        from .test_reviews import file
        from .models import HomeworkPDF
        pid=self.identity(public=1)
        note=self.client.post('/my-notes/',dict(action='save',title='Lecture',course='Physics',document=file())).json()['id']
        entry=self.client.post('/study/',dict(action='save',kind='homework',title='HW',data='{}',pdf=file())).json()['id']
        version=self.client.post('/study/',dict(action='list')).json()['items'][0]['updated']
        self.assertEqual(self.call('publish',id=entry,version=version).status_code,400)
        self.client.force_login(self.b)
        self.identity(public=1)
        self.assertEqual(self.call('shareNote',id=note).status_code,404)
        self.client.force_login(self.a)
        self.call('shareNote',id=note)
        self.call('publish',id=entry,version=version,include=1)
        work=self.call('view',id=pid).json()['work']
        self.assertEqual(len(work),2)
        urls=['/portfolio/%s/%s/'%(x['entry__kind'],x['id']) for x in work]
        HomeworkPDF.objects.filter(entry_id=entry).update(content=b'private replacement')
        self.client.logout()
        for url in urls:
            self.assertEqual(self.client.get(url).content,file().read())
        self.client.force_login(self.a)
        self.call('hideNote',id=note)
        self.assertEqual(self.client.get(urls[1]).status_code,404)
        self.call('shareNote',id=note)
        self.identity()
        self.identity(public=1)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code,404)

    def test_lab_data_opt_in(self):
        pid=self.identity(public=1)
        e=StudyEntry.objects.create(owner=self.a,kind='experiment',title='Fall',data={'Conclusion':'Done','filetext':'1,2','filename':'run.csv'})
        version=self.client.post('/study/',dict(action='list')).json()['items'][0]['updated']
        for include in (0,1,0):
            self.call('publish',id=e.pk,version=version,include=include)
            work=self.call('view',id=pid).json()['work'][0]
            self.assertEqual('filetext' in work['body'],bool(include))

    def test_library_independent(self):
        from .test_reviews import file
        self.identity()
        entry=StudyEntry.objects.create(owner=self.a,kind='experiment',title='Secret')
        links=json.dumps(['report:'+str(entry.id)])
        pk=self.client.post('/my-notes/',dict(action='save',title='Course notes',course='Motion',latex='Example',document=file(),resources=links)).json()['id']
        path=f'/portfolio/library/{pk}/'
        self.assertEqual(self.client.get(path).status_code,404)
        self.client.force_login(self.b)
        self.assertEqual(self.client.post('/my-notes/',dict(action='listNote',id=pk)).status_code,404)
        self.assertEqual(self.client.post('/my-notes/',dict(action='save',title='Test',course='Lab',latex='Hi',resources=links)).status_code,400)
        self.client.force_login(self.a)
        self.client.post('/my-notes/',dict(action='listNote',id=pk))
        self.client.logout()
        note=self.call('library').json()['notes'][0]
        self.assertEqual(note['latex'],'Example')
        self.assertNotIn('resources',note)
        self.assertEqual(self.client.get(path).status_code,200)
        self.client.force_login(self.a)
        self.client.post('/my-notes/',dict(action='unlistNote',id=pk))
        self.assertEqual(self.client.get(path).status_code,404)
        self.assertEqual(self.client.post('/my-notes/',dict(action='list')).json()['notes'][0]['resources'],json.loads(links))

    def test_sections(self):
        sections={'Projects':[['Detector','Lab','2026','Photon counting','https://example.org']]*2}
        pid=self.identity(public=1,sections=json.dumps(sections))
        self.assertEqual(self.call('view',id=pid).json()['profile']['details']['sections'],sections)
        self.assertEqual(self.call('profile',name='A',sections='{"Awards":[1]}').status_code,400)

    def test_username_profile(self):
        self.identity()
        self.assertEqual(self.client.get('/in/author').status_code,404)
        urls=dict(github='https://github.com/author',linkedin='https://www.linkedin.com/in/author',website='https://example.org',projectSite='https://example.org/work')
        self.identity(public=1,**urls)
        self.client.logout()
        self.assertEqual(self.client.get('/in/author').status_code,200)
        card=self.call('view',username='author').json()['profile']
        self.assertEqual(card['username'],'author')
        for k,v in urls.items():
            self.assertEqual(card['details'][k],v)
        self.client.force_login(self.a)
        for bad in ('javascript:alert(1)','https://github.com.example.org/author'):
            self.assertEqual(self.call('profile',name='Author',github=bad).status_code,400)
        self.identity()
        self.assertEqual(self.client.get('/in/author/').status_code,404)
