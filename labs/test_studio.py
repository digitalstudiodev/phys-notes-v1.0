from django.test import TestCase,override_settings
from django.contrib.auth import get_user_model
from .models import Lesson,StudentNote

class StudioTests(TestCase):
    def setUp(self):
        self.user=get_user_model().objects.create_user('learner')
        self.owner=get_user_model().objects.create_superuser('editor','editor@example.org','test-credentials')
        self.client.force_login(self.user)
    def test_editor(self):
        self.assertEqual(self.client.get('/admin/').status_code,302)
        self.client.force_login(self.owner)
        for path in ('','labs/book/','labs/lesson/add/','labs/studentnote/','labs/lesson/','labs/lesson/orbit/change/'):
            self.assertEqual(self.client.get('/admin/'+path).status_code,200)
        self.assertEqual(self.client.get('/admin/labs/studentnote/add/').status_code,403)
        n=StudentNote.objects.create(owner=self.user,title='New guide',library=True)
        self.assertContains(self.client.get('/admin/labs/studentnote/'),'New guide')
        self.client.post(f'/admin/labs/studentnote/{n.pk}/change/',{'_save':'Save'})
        self.assertNotContains(self.client.get('/catalog/'),'New guide')
        l=Lesson.objects.values().get(slug='orbit')
        l['title']='Orbital mechanics'
        self.assertEqual(self.client.post('/admin/labs/lesson/orbit/change/',l).status_code,302)
        self.client.logout()
        d=self.client.get('/catalog/').json()
        self.assertIn('Orbital mechanics',[v['title'] for v in d['lessons']])
        self.assertNotContains(self.client.get('/catalog/'),'app.notion.com')
    def test_graph(self):
        d=dict(lower=0,upper=4,initial=1,x_label='x',y_label='y',formula='sin(x)+x**2')
        self.assertEqual(self.client.post('/graph-preview/',d).status_code,403)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post('/graph-preview/',d).json()['tree'][0],'+')
        d['formula']='unknown(x)'
        self.assertEqual(self.client.post('/graph-preview/',d).status_code,400)
        self.assertEqual(self.client.get('/admin/labs/note/add/').status_code,404)
        self.assertContains(self.client.get('/admin/labs/lesson/orbit/change/'),'Interactive draft preview')
        self.assertEqual(self.client.get('/')['X-Frame-Options'],'SAMEORIGIN')
    def test_catalog(self):
        cat=self.client.get('/catalog/').json()
        self.assertEqual(len(cat['books']),75)
        self.assertEqual(len(cat["lessons"]),260)
        for l in cat['lessons']:
            self.assertTrue(l['source_url'].startswith('https://phys.libretexts.org/'))
            self.assertTrue(l['worked_example'])
    def test_new_lab_and_affiliate(self):
        self.client.force_login(self.owner)
        l=Lesson.objects.values().get(slug='orbit')
        l.update(slug='quadratic',title='A quadratic',simulation='',formula='3*x**2',x_label='distance',y_label='value',lower=-5,upper=5,initial=1)
        self.assertEqual(self.client.post('/admin/labs/lesson/add/',l).status_code,302)
        self.assertEqual(next(v for v in self.client.get('/catalog/').json()['lessons'] if v['slug']=='quadratic')['tree'][0],'*')
        from .models import Book
        book=Book.objects.first()
        book.affiliate='https://example.org/ref?code=123'
        book.full_clean();book.save()
        self.assertContains(self.client.get('/catalog/'),'https://example.org/ref?code=123')
