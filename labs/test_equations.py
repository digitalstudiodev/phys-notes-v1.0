import json
import re
from django.test import TestCase


class EquationLibraryTests(TestCase):
    def test_subjects_links_and_models(self):
        page = self.client.get('/').content.decode()
        def data(name):
            return json.loads(re.search(r'^const '+name+r'=(.+)$',page,re.M)[1])
        labs = {x['slug'] for x in self.client.get('/catalog/').json()['lessons']}
        sources = data('sources13')
        rows = data('atlas13')
        self.assertEqual(len(sources),13)
        self.assertEqual(len({row[0] for row in rows}),len(rows))
        self.assertEqual(len(rows),912)
        self.assertEqual(sum(bool(row[-1]) for row in rows),134)
        for key,section,name,tex,lab,model in rows:
            self.assertEqual(len(sources[key[:2]]),1)
            self.assertIn(lab,labs)
            self.assertTrue(name and section and tex)
        topics = data('mathUnits')+data('moreMath')
        self.assertEqual(len(topics),24)
        self.assertEqual(len(data('mathReadings')),len(topics))
        for (name,keys),url in zip(topics,data('mathReadings')):
            self.assertTrue(url.startswith('https://math.libretexts.org/'))
            self.assertTrue(set(keys.split()) <= labs)
