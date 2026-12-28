from unittest.mock import patch
from django.core.cache import cache
from django.contrib.auth.models import User
from django.test import TestCase
from .models import ReadingSource,SavedReading,ReadingMark


class ReadingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.a=User.objects.create_user('reader')
        self.b=User.objects.create_user('stranger')
        self.item=ReadingSource.objects.create(url='https://arxiv.org/abs/2401.00001v1',title='Physics',provider='arXiv',summary='α🌕 wave optics')

    def call(self,action,**kwargs):
        return self.client.post('/reading-room/',dict(id=self.item.pk,action=action,**kwargs))

    @patch('labs.reading_room.download')
    def test_search(self,download):
        download.return_value=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2304.00001v1</id><title>Light</title><author><name>Student</name></author><summary>Waves and light</summary></entry></feed>'
        r=self.call('search',source='arXiv',q='Light').json()['items']
        self.assertEqual(r[0]['author'],'Student')
        self.assertEqual(r[0]['url'],'https://arxiv.org/abs/2304.00001v1')
        download.return_value=b'<rss><channel><item><title>Interference</title><link>https://phys.org/news/2026-12-waves.html</link><description>Two waves</description></item></channel></rss>'
        self.assertEqual(len(self.call('search',source='Phys.org',q='waves').json()['items']),1)
        self.assertFalse(self.call('search',source='Phys.org',q='other').json()['items'])

    @patch('labs.reading_room.download')
    def test_access(self,download):
        download.side_effect=[b'<div class="abs-license"><a href="https://creativecommons.org/licenses/by/4.0/"></a></div>',b'<article><p>'+b'wave '*110+b'</p><script>unsafe</script></article>']
        r=self.call('open').json()
        self.assertGreater(len(r['text']),400)
        self.assertNotIn('unsafe',r['text'])
        self.assertEqual(self.call('save').status_code,403)
        self.client.force_login(self.a)
        data=dict(start=3,end=7,quote='wave',note='Test',color='mint')
        m=self.call('mark',**data).json()['marks'][0]
        self.assertEqual(self.call('mark',**data).status_code,400)
        self.assertEqual(self.call('search',source='saved').json()['items'][0]['count'],1)
        self.assertEqual(self.call('edit',mark=m['id'],note='Changed').json()['marks'][0]['note'],'Changed')
        self.client.force_login(self.b)
        self.assertFalse(self.call('open').json()['marks'])
        self.call('save')
        self.assertEqual(self.call('delete',mark=m['id']).status_code,404)
        self.client.force_login(self.a)
        self.assertFalse(self.call('delete',mark=m['id']).json()['marks'])
        self.call('mark',**data)
        self.call('remove')
        self.assertFalse(ReadingMark.objects.exists())
        self.assertEqual(SavedReading.objects.count(),1)

    @patch('labs.reading_room.download',return_value=b'<article><p>Restricted text</p></article>')
    def test_private(self,fetch):
        self.client.force_login(self.a)
        self.assertEqual(self.call('open').json()['text'],self.item.summary)
        self.assertEqual(self.call('import',text='Private document and analysis').status_code,200)
        r=self.call('open').json()
        offset=r['text'].index('Private')
        self.assertEqual(self.call('mark',start=offset,end=offset+7,quote='Private').status_code,200)
        self.client.force_login(self.b)
        self.assertNotIn('Private',self.call('open').json()['text'])
