from django.contrib.auth import get_user_model
from django.test import TestCase
from .models import Note, StudentNote

class SavedNotesTests(TestCase):
    def setUp(self):
        self.learner=get_user_model().objects.create_user('learner')
        self.other=get_user_model().objects.create_user('peer')
        self.public=StudentNote.objects.create(owner=self.other,title='Vector analysis',course='Mechanics',library=True,latex='Read this',resources=['compute:2','lab:orbit'])
        self.private=StudentNote.objects.create(owner=self.other,title='Draft',course='Mechanics',published=True)
    def toggle(self,n,saved='1'):
        return self.client.post('/api/',{'action':'note-save','note':n.pk,'saved':saved})
    def state(self):
        return self.client.post('/api/',{'action':'state'}).json()['savedNotes']
    def test_bookmark_isolation(self):
        self.assertEqual(self.toggle(self.public).status_code,403)
        self.client.force_login(self.learner)
        self.toggle(self.public)
        self.toggle(self.public)
        self.assertEqual(self.state(),[self.public.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.state(),[])
        self.client.force_login(self.learner)
        self.assertEqual(self.toggle(self.public,'0').json()['savedNotes'],[])
    def test_visibility(self):
        self.client.force_login(self.learner)
        self.assertEqual(self.toggle(self.private).status_code,404)
        self.toggle(self.public)
        self.public.library=False
        self.public.save()
        self.assertEqual(self.state(),[])
        self.assertEqual(self.client.get('/catalog/').json()['notes'],[])
        self.learner.is_superuser=True
        self.learner.save()
        self.assertEqual(self.toggle(self.private).status_code,404)
    def test_website_and_paths(self):
        Note.objects.create(title='Old guide',public=True,body='Old copy')
        response=self.client.get('/',HTTP_HOST='www.phys-notes.com')
        self.assertContains(response,'Phys Notes')
        self.assertContains(response,'Job board')
        self.assertContains(response,'Start here')
        self.assertNotContains(response,'app.notion.com')
        notes=self.client.get('/catalog/').json()['notes']
        self.assertEqual([x['id'] for x in notes],[self.public.pk])
        self.assertEqual(notes[0]['links'],[])
        self.assertEqual(self.client.get('/college/').json()['entries'],notes)
        self.other.is_active=False
        self.other.save()
        self.assertEqual(self.client.get('/college/').json()['entries'],[])
