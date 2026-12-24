import json
import re
from django.test import TestCase


class MediaTests(TestCase):
    def test_media_coverage(self):
        page=self.client.get('/').content.decode()
        videos=json.loads(re.search(r'^const films=(.+)$',page,re.M)[1])
        sims=json.loads(re.search(r'^const experiments=(.+)$',page,re.M)[1])
        slugs={x['slug'] for x in self.client.get('/catalog/').json()['lessons']}
        self.assertEqual(set(videos),slugs)
        self.assertTrue(set(sims)<=slugs)
        self.assertGreaterEqual(len(sims),65)
        for pair in videos.values():
            self.assertEqual(len(set(a[0] for a in pair)),2)
            for video,title,_ in pair:
                self.assertRegex(video,r'^[\w-]{11}$')
                self.assertTrue(title)
        for slug,title,task,modern in sims.values():
            self.assertRegex(slug,r'^[a-z0-9-]+$')
            self.assertTrue(title and len(task)>40)

    def test_embeds(self):
        page=self.client.get('/').content.decode()
        self.assertIn('src="${esc(phETSource(slug,modern))}"',page)
        self.assertNotIn('allowPhET',page)
