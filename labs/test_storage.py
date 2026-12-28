from io import BytesIO
from zipfile import ZipFile
from django.contrib.auth import get_user_model
from django.test import TestCase
from companion import bridge
from tempfile import TemporaryDirectory


class StorageTests(TestCase):
    def test_namespace(self):
        def namespace():
            return self.client.post('/api/').json()['space']
        self.assertEqual(namespace(),'')
        self.client.force_login(get_user_model().objects.create_user('alpha'))
        first=namespace()
        self.assertEqual(len(first),32)
        self.assertEqual(first,namespace())
        self.client.force_login(get_user_model().objects.create_user('beta'))
        self.assertNotEqual(first,namespace())

    def test_package(self):
        self.client.force_login(get_user_model().objects.create_user('alpha'))
        response=self.client.get('/personal-companion/')
        with ZipFile(BytesIO(b''.join(response.streaming_content))) as archive:
            self.assertEqual(set(archive.namelist()),{'README.md','bridge.py','example.json'})
            self.assertIsNone(archive.testzip())

    def test_local_roundtrip(self):
        with TemporaryDirectory() as folder:
            bridge.check(dict(type='Local folder',path=folder))
