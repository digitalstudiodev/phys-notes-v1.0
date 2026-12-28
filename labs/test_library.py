from django.test import TestCase,override_settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from .models import LibraryItem,LibraryBlock
from .library import MB


class LibraryTest(TestCase):
    def setUp(self):
        self.a,self.b,self.c=[get_user_model().objects.create_user(n) for n in ['owner','viewer','other']]
        self.client.force_login(self.a)
        self.folder=self.call('folder',name='Optics').json()['id']
        self.child=self.call('folder',id=self.folder,name='Results').json()['id']
        self.item=self.upload('report.txt',b'original',self.child).json()['id']

    def call(self,action,**data):
        return self.client.post('/library/',dict(action=action,**data))

    def upload(self,name,b,parent=''):
        return self.call('upload',id=parent,name=name,file=SimpleUploadedFile(name,b))

    def get(self,key,suffix='',**kwargs):
        return self.client.get('/library/file/'+str(key)+'/'+suffix,**kwargs)

    def test_folders(self):
        self.assertEqual(self.call('move',id=self.folder,parent=self.child).status_code,400)
        self.assertEqual(self.call('delete',id=self.child).status_code,400)
        self.assertEqual(self.call('rename',id=self.item,name='wrong.exe').status_code,400)
        self.assertEqual(self.call('rename',id=self.item,name='new.txt').status_code,200)
        self.assertEqual(self.call('move',id=self.item,parent='').status_code,200)
        self.assertIsNone(LibraryItem.objects.get(id=self.item).parent)
        self.call('delete',id=self.item)
        self.assertFalse(LibraryBlock.objects.exists())

    def test_access(self):
        self.call('share',id=self.folder,username='viewer',role='viewer')
        self.client.force_login(self.b)
        self.assertEqual(len(self.call('list',shared='1').json()['items']),1)
        self.assertEqual(self.call('list',id=self.child).json()['items'][0]['role'],'viewer')
        self.assertEqual(b''.join(self.get(self.item).streaming_content),b'original')
        self.assertEqual(self.call('delete',id=self.item).status_code,403)
        self.assertEqual(self.call('share',id=self.item,username='other').status_code,403)
        self.assertEqual(self.upload('test.txt',b'not allowed',self.child).status_code,403)
        def replace():return self.call('replace',id=self.item,revision=1,file=SimpleUploadedFile('new.txt',b'updated'))
        self.assertEqual(replace().status_code,403)
        self.client.force_login(self.a)
        self.call('share',id=self.folder,username='viewer',role='editor')
        self.client.force_login(self.b)
        self.assertEqual(replace().status_code,200)
        self.assertEqual(replace().status_code,409)
        self.assertEqual(self.get(self.item,'?original=1').status_code,404)
        self.client.force_login(self.a)
        self.assertEqual(b''.join(self.get(self.item,'?original=1').streaming_content),b'original')
        self.assertEqual(b''.join(self.get(self.item).streaming_content),b'updated')
        self.call('revoke',id=self.folder,username='viewer')
        self.client.force_login(self.b)
        self.assertEqual(self.get(self.item).status_code,404)
        self.assertEqual(self.call('list',id=self.child).status_code,404)
        self.client.logout()
        self.assertEqual(self.call('list').status_code,403)
        self.assertEqual(self.get(self.item).status_code,404)

    def test_ranges(self):
        key=self.upload('example.mp4',b'a'*MB+b'bcde').json()['id']
        r=self.get(key,HTTP_RANGE='bytes=1048574-1048577')
        self.assertEqual(r.status_code,206)
        self.assertEqual(b''.join(r.streaming_content),b'aabc')
        self.assertEqual(b''.join(self.get(key,HTTP_RANGE='bytes=-3').streaming_content),b'cde')
        self.assertEqual(self.get(key,HTTP_RANGE='bytes=9999999-').status_code,416)
        self.assertEqual(self.get(key)['Content-Type'],'video/mp4')
        self.client.force_login(self.c)
        self.assertEqual(self.get(key,HTTP_RANGE='bytes=0-').status_code,404)

    @override_settings(LIBRARY_USER_MB=1)
    def test_limits(self):
        for name in ('bad.docx','bad.xlsx','bad.pdf','bad.html','../not.txt'):
            self.assertEqual(self.upload(name,b'junk').status_code,400)
        self.assertEqual(self.upload('huge.mp3',b'm'*MB).status_code,400)
