import json
from django.test import TestCase
from django.conf import settings
from .courses import CAT

class ReaderContentTests(TestCase):
    def test_lesson(self):
        payload=self.client.get('/reader/8-01sc/').json()
        pages=list(payload['pages'].values())
        x=next(p for p in pages if p['file']=='mit801sc_f16_coursetextbook.pdf')
        response=self.client.get('/reading/'+x['reading']+'/')
        self.assertEqual(response.status_code,200)
        content=json.loads(b''.join(response.streaming_content))
        self.assertEqual(len(content),x['pageCount'])
        self.assertGreater(len(content),100)
        self.assertTrue(any(content[10:]))
        self.assertTrue(any(p.get('video') and p.get('transcript') for p in pages))

    def test_scan_and_validation(self):
        img=next((settings.BASE/'scans30').glob('*.jpg'))
        digest,n=img.stem.split('-')
        r=self.client.get(f'/scan/{digest}/{n}/')
        self.assertEqual(r['Content-Type'],'image/jpeg')
        r.close()
        self.assertEqual(self.client.get('/reading/settings/').status_code,404)
        self.assertEqual(self.client.get('/reading/'+'0'*64+'/').status_code,404)
