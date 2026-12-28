import json
from django.test import TestCase
from django.contrib.auth import get_user_model
from .courses import CAT

class Collections(TestCase):
    def test_access(self):
        url='/study-collections/'
        def post(**kw):
            return self.client.post(url,kw)
        self.assertEqual(post(topic='graphs').status_code,403)
        first=get_user_model().objects.create_user('one')
        second=get_user_model().objects.create_user('two')
        for topic,entry in [('graphs',dict(title='Test',equation='51-352-0',inputs=[1,2])),(next(iter(CAT)),dict(title='Lecture',path='lesson',quote='Momentum',note='Vector'))]:
            self.client.force_login(first)
            uid=post(topic=topic,action='add',entry=json.dumps(entry)).json()['items'][0]['uid']
            self.client.force_login(second)
            self.assertEqual(post(topic=topic).json()['items'],[])
            self.client.force_login(first)
            self.assertEqual(len(post(topic=topic).json()['items']),1)
            self.assertEqual(post(topic=topic,action='remove',uid=uid).json()['items'],[])
