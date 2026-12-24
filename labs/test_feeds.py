import os
from unittest.mock import patch
from django.core.cache import cache
from django.test import SimpleTestCase
from .feeds import posting


class FeedTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    @patch.dict(os.environ,{'JSEARCH_API_KEY':'demo'})
    @patch('labs.feeds.read')
    def test_board(self,read):
        links=['https://www.linkedin.com/jobs/view/12345?tracking=x','https://indeed.com/viewjob?jk=abc',
               'https://example.com/viewjob?jk=abc','https://linkedin.com.example.com/jobs/view/1']
        read.return_value={'data':[dict(job_title='Physicist',job_description='Test optics',job_apply_link=u,apply_options=[dict(apply_link=u)]) for u in links]}
        rows=self.client.get('/openings/').json()['items']
        self.assertEqual([r['source'] for r in rows],['LinkedIn','Indeed'])
        self.assertEqual(rows[0]['description'],'Test optics')
        self.assertIsNone(posting('https://www.linkedin.com/jobs/search/'))
        self.assertIsNone(posting('https://evilindeed.com/viewjob?jk=x'))

    @patch.dict(os.environ,{'JSEARCH_API_KEY':'','RAPIDAPI_KEY':'','OPENWEBNINJA_API_KEY':''})
    def test_missing_key(self):
        self.assertEqual(self.client.get('/openings/').json()['status'],'unconfigured')

    @patch('labs.feeds.read')
    def test_deadlines(self,read):
        read.return_value={'hits':{'hits':[dict(id=1,metadata=dict(position='Intern',deadline_date=d)) for d in ['2000-01-01','2099-01-01']]}}
        self.assertEqual(len(self.client.get('/opportunities/').json()['items']),1)

    @patch('labs.resources.urlopen')
    def test_news(self,read):
        raw=b'<rss xmlns="urn:test"><channel><item><title>Optics</title><description><![CDATA[<p>New lens</p>]]></description><link>https://phys.org/news/lens.html</link></item></channel></rss>'
        read.return_value.__enter__.return_value.read.side_effect=[raw]
        data=self.client.get('/articles/').json()
        self.assertEqual(data['items'][0]['summary'],'New lens')
        cache.delete('physics')
        read.side_effect=TimeoutError
        stale=self.client.get('/articles/').json()
        self.assertTrue(stale['stale'])
        self.assertEqual(stale['items'],data['items'])

    @patch('labs.resources.urlopen')
    def test_additional_feeds(self,read):
        for path,link in [('papers','https://arxiv.org/abs/2501.00001')]:
            read.return_value.__enter__.return_value.read.return_value=('<rss xmlns:dc="urn:dc"><channel><item><title>Study</title><link>'+link+'</link><dc:creator>Author</dc:creator><description>Summary</description></item><item><title>Bad</title><link>https://other.org/a/x</link></item></channel></rss>').encode()
            rows=self.client.get('/articles/'+path+'/').json()['items']
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['url'],link)
            self.assertEqual(rows[0]['author'],'Author')

    @patch.dict(os.environ,{'JSEARCH_API_KEY':'demo','JSEARCH_PROVIDER':'openwebninja'})
    @patch('labs.feeds.read')
    def test_second_query(self,read):
        read.side_effect=[{'data':[]},{'data':[dict(job_title='Engineer',apply_options=[dict(apply_link='https://www.indeed.com/jobs?vjk=1234')])]}]
        result=self.client.get('/openings/').json()
        self.assertEqual(result['items'][0]['source'],'Indeed')
        self.assertEqual(read.call_args.args[1],{'x-api-key':'demo'})

    @patch.dict(os.environ,{'JSEARCH_API_KEY':'demo','JSEARCH_PROVIDER':'rapidapi'})
    @patch('labs.feeds.read')
    def test_job_errors(self,read):
        from urllib.error import HTTPError
        for code,status in [(401,'unauthorized'),(403,'subscription'),(429,'quota')]:
            cache.clear()
            read.side_effect=HTTPError('test',code,'',{},None)
            self.assertEqual(self.client.get('/openings/').json()['status'],status)

    @patch('labs.resources.urlopen')
    def test_feed_urls(self,read):
        read.return_value.__enter__.return_value.read.return_value=b'<rss/>'
        for path,url in [('/articles/','https://phys.org/rss-feed/'),('/articles/papers/','https://rss.arxiv.org/rss/cs')]:
            self.client.get(path)
            self.assertEqual(read.call_args_list[0].args[0].full_url,url)
            read.reset_mock()

    def test_transport(self):
        from .feeds import failure_code,job_rows
        import socket,ssl
        from urllib.error import URLError
        self.assertEqual(failure_code(URLError(ssl.SSLCertVerificationError())),'certificate')
        self.assertEqual(failure_code(URLError(socket.gaierror())),'dns')
        self.assertEqual(failure_code(URLError(TimeoutError())),'timeout')
        for payload in [[],{'data':{'jobs':[]}}, {'status':'success','results':[]}]:
            self.assertEqual(job_rows(payload),[])

    def test_world_removed(self):
        self.assertEqual(self.client.get('/articles/world/').status_code,404)

    @patch('labs.feeds.urlopen')
    def test_compressed(self,connect):
        import gzip
        from .feeds import read
        import io
        response=io.BytesIO(gzip.compress(b'{"data":[]}'))
        response.headers={'Content-Encoding':'gzip'}
        connect.return_value.__enter__.return_value=response
        self.assertEqual(read('https://jsearch.p.rapidapi.com/search'),{'data':[]})
