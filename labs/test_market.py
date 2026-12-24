from datetime import timedelta
from unittest.mock import patch
from django.test import TestCase,override_settings
from django.utils.timezone import now
from django.contrib.auth import get_user_model
from .models import MarketSnapshot
from . import market

@override_settings(MARKET_AUTO_REFRESH=False)
class MarketTests(TestCase):
    def test_snapshot(self):
        d=self.client.get('/market/').json()
        self.assertTrue(d['sample'])
        self.assertEqual(len(d['jobs']),22)
        self.assertEqual(len(d['research']),8)
        self.assertEqual(d['series'],[])
    def test_live_comparison_and_fallback(self):
        stamp=now()
        for days,board,n in [(2,'a',3),(1,'a',2),(1,'b',3),(0,'a',4),(0,'b',3)]:
            t=stamp-timedelta(days=days)
            MarketSnapshot.objects.create(day=t.date(),source='board:'+board,captured=t,payload=[{'title':'Optical scientist'}]*n)
        d=market.dashboard()
        self.assertEqual([v['count'] for v in d['series']],[5,7])
        self.assertFalse(d['sample'])
        self.assertEqual(d['sources'],2)
        with patch('labs.market.now',return_value=stamp+timedelta(hours=25)):
            self.assertTrue(market.dashboard()['sample'])
    @patch('labs.market.read')
    def test_adapters(self,read):
        read.return_value='{"jobs":[{"id":1,"title":"Photonic engineer","absolute_url":"https://example.org/job"},{"id":2,"title":"Accountant","absolute_url":"https://example.org/a"},{"id":3,"title":"Laser engineer","absolute_url":"javascript:void(0)"}]}'
        self.assertEqual(len(market.jobs('ionq')),1)
        read.return_value='<p>Tue, 22 Dec 2026</p><p>Mon, 21 Dec 2026</p>Total of <strong>1,210</strong> entries'
        self.assertEqual(market.research(market.SEED['research'][0])['count'],1210)
        read.return_value='The median annual wage for physicists was $120,000 in May 2026. Overall employment of physicists and astronomers is projected to grow 8 percent from 2026 to 2036. About 1,600 openings for physicists and astronomers are projected each year.'
        self.assertEqual(market.bls()['openings'],1600)
    def test_readings(self):
        data=self.client.get('/catalog/').json()['lessons']
        self.assertEqual(len(data),100)
        for l in data:
            self.assertTrue(l['equation'] and l['derivation'] and l['reasoning'])
            self.assertTrue(l['textbook_url'].startswith('https://phys.libretexts.org/'))
            self.assertLessEqual(len(l['excerpt'].split()),25)
            self.assertIsInstance(l['solution'],float)
            self.assertIsInstance(l['transfer_answer'],float)
    def test_grades(self):
        student=get_user_model().objects.create_user('teststudent')
        self.client.force_login(student)
        for k,v in [('checkpoint','2'),('assessment','3'),('reflection','Testing a prediction')]:
            self.client.post('/api/',{'action':'write','key':'orbit',k:v})
        record=self.client.post('/api/',{'action':'state'}).json()['records']['orbit']
        self.assertEqual(record['checkpoint'],'2')
        self.assertEqual(record['assessment'],'3')
        self.assertEqual(record['reflection'],'Testing a prediction')

    @patch('labs.market.read')
    def test_board_fallback(self,read):
        read.side_effect=[TimeoutError(),'<a href="/ionq/jobs/123"><p>Laser Physicist</p><p>Boston</p></a>']
        self.assertEqual(market.jobs('ionq')[0]['location'],'Boston')
