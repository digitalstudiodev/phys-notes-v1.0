from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils.timezone import now

from .models import MarketSnapshot
from . import trends45


class ArchiveTests(TestCase):
    def setUp(self):
        self.days = []
        for age, count in ((130,1), (3,2), (0,3)):
            stamp = now()-timedelta(days=age)
            self.days.append(stamp.date().isoformat())
            rows = [dict(id=str(i), areas=['quantum'], title=f'Physics {age}', company='Test')
                    for i in range(count)]
            MarketSnapshot.objects.create(source=trends45.SOURCE, day=stamp.date(),
                captured=stamp, payload=dict(items=rows, failed={}))

    def test_selected_report(self):
        first, second, last = self.days
        data = self.client.get('/market-trends/', {'date':second}).json()
        self.assertEqual(data['dates'], [last,second,first])
        self.assertEqual(data['day'],second)
        self.assertEqual(data['before'],first)
        self.assertEqual([p['day'] for p in data['series']], [first,second])
        self.assertEqual(data['titles'], [['Physics 3',2]])
        self.assertEqual(data['areas'][0]['before'],1)
        self.assertEqual(data['areas'][0]['count'],2)
        self.assertEqual(len(data['items']),2)
        self.assertEqual(self.client.get('/market-trends/').json()['day'],last)

    def test_missing_date_never_returns_latest(self):
        for day,code in [('2024-02-31',400),('bad',400),('1999-01-01',404)]:
            r=self.client.get('/market-trends/', {'date':day})
            self.assertEqual(r.status_code,code)
            self.assertEqual(r.json()['items'],[])

    @patch('labs.trends45.config',return_value=('rapidapi','dummy'))
    @patch('labs.trends45.jobs',return_value=[dict(url='https://www.linkedin.com/jobs/view/123', title='New physics job')])
    def test_refresh_retains_old_reports(self, jobs, config):
        trends45.refresh(force=True)
        data=self.client.get('/market-trends/',{'date':self.days[0]}).json()
        self.assertEqual(data['items'][0]['title'],'Physics 130')
        self.assertEqual(len(data['dates']),3)
        self.assertIsNone(data['before'])
