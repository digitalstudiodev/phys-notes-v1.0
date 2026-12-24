import json
from unittest.mock import patch
from django.core.cache import cache
from django.test import TestCase
from django.contrib.auth import get_user_model


class TriviaTests(TestCase):
    def setUp(self):
        cache.delete_many(['science-bank', 'science-lock'])
        self.addCleanup(cache.delete_many, ['science-bank', 'science-lock'])

    @patch('labs.trivia.urlopen')
    def test_filter_decode_and_cache(self, fetch):
        rows = [dict(question=q, correct_answer='A', incorrect_answers=['B','C','D'])
                for q in ['Projectile speed &amp; direction?', 'Where do turtles live?']]
        fetch.return_value.__enter__.return_value.read.return_value = json.dumps({'results': rows})
        for _ in range(2):
            data = self.client.get('/trivia/projectile/').json()['questions']
            self.assertEqual(data, [dict(prompt='Projectile speed & direction?', choices=list('ABCD'))])
        fetch.assert_called_once()

    @patch('labs.trivia.urlopen', side_effect=TimeoutError())
    def test_outage(self, fetch):
        self.assertEqual(self.client.get('/trivia/unknown/').status_code,404)
        self.assertEqual(self.client.get('/trivia/atom/').json()['questions'], [])
        fetch.assert_called_once()

    def test_private_result(self):
        self.client.force_login(get_user_model().objects.create_user('learner'))
        self.client.post('/api/',dict(action='write',key='atom',result='Mini-exam · 8/10'))
        self.assertEqual(self.client.post('/api/',dict(action='state')).json()['records']['atom']['result'],'Mini-exam · 8/10')
        self.client.logout()
        self.assertEqual(self.client.post('/api/',dict(action='state')).json()['records'],{})
