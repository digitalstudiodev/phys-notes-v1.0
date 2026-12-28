from unittest.mock import patch
from bs4 import BeautifulSoup
from django.test import TestCase
from django.contrib.auth import get_user_model
from .textbooks import catalog, key, parse, valid, TextbookPage


class ReaderTests(TestCase):
    url='https://phys.libretexts.org/Bookshelves/Test'
    def document(self,license='by'):
        return BeautifulSoup(f'''<h1>Forces</h1><div class="mt-content-container">
        <p onclick="alert()">Force and acceleration</p><img src="/diagram.png" onerror="fail()">
        <a href="javascript:fail()">link</a><script>evil()</script>
        <div class="autoattribution">Author <a href="https://creativecommons.org/licenses/{license}/4.0">license</a></div>
        </div>''','html.parser')

    def test_reuse(self):
        page=parse(self.document(),self.url)
        self.assertIn('Author',page['credit'])
        self.assertIn('Force and acceleration',page['html'])
        for bad in ['onerror','onclick','javascript:','script']:
            self.assertNotIn(bad,page['html'])
        self.assertNotIn('html',parse(self.document('by-nd'),self.url))
        self.assertFalse(valid('https://example.com/Bookshelves/Untrusted'))

    def test_seed(self):
        data=catalog()
        for subject,k in data['roots'].items():
            self.assertTrue(data['items'][k]['children'])
            self.assertTrue(any(x.get('html') and not x.get('children') and x['url'].startswith('https://'+subject+'.') for x in data['items'].values()))
        for k,node in data['items'].items():
            self.assertEqual(key(node['url']),k)
            for i in node.get('children',[]):
                self.assertIn(i,data['items'])
            if 'html' in node:
                self.assertTrue(node['credit'])
                self.assertTrue(node['license'])

    @patch('labs.textbooks.fetch')
    def test_import_cache(self,fetch):
        fetch.return_value=self.document()
        k=key(self.url)
        TextbookPage.objects.create(pk=k,page={'url':self.url,'title':'Test'})
        for i in range(2):
            response=self.client.get('/textbooks/'+k+'/')
            self.assertIn('Force',response.json()['html'])
        fetch.assert_called_once_with(self.url)
        self.assertEqual(self.client.get('/textbooks/nope/').status_code,404)

    def test_state_private(self):
        path='/textbooks/progress/'
        self.assertEqual(self.client.get(path).status_code,403)
        self.client.force_login(get_user_model().objects.create_user('reader'))
        page=next(iter(catalog()['items']))
        self.assertEqual(self.client.post(path,dict(page=page,state='{"bookmark":true,"marks":[]}')).status_code,200)
        self.assertTrue(self.client.get(path).json()[page]['bookmark'])
        self.client.force_login(get_user_model().objects.create_user('other'))
        self.assertEqual(self.client.get(path).json(),{})

    def test_hide_noncommercial(self):
        k=next(k for k,x in catalog()['items'].items() if x.get('html') and '/by-nc' in x.get('license',''))
        with self.settings(TEXTBOOK_ALLOW_NC=False):
            for x in (self.client.get('/textbooks/').json()['items'][k], self.client.get('/textbooks/'+k+'/').json()):
                self.assertNotIn('html',x)
                self.assertIn('url',x)
