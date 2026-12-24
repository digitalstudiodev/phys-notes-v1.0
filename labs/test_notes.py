from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from .models import Note, NoteBookmark

class SavedNotesTests(TestCase):
    def setUp(self):
        self.learner=get_user_model().objects.create_user('learner')
        self.other=get_user_model().objects.create_user('peer')
        self.public=Note.objects.filter(public=True).first()
        self.private=Note.objects.filter(public=False).first()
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
        self.public.public=False
        self.public.save()
        self.assertEqual(self.state(),[])
        self.assertNotIn(self.public.pk,[n['id'] for n in self.client.get('/catalog/').json()['notes']])
        self.learner.is_superuser=True
        self.learner.save()
        self.assertIn(self.private.pk,self.toggle(self.private).json()['savedNotes'])
        self.private.delete()
        self.assertEqual(NoteBookmark.objects.count(),1)
    def test_website_and_paths(self):
        response=self.client.get('/',HTTP_HOST='www.phys-notes.com')
        self.assertContains(response,'Phys Notes')
        self.assertContains(response,'Job board')
        self.assertContains(response,'Start here')
        self.assertNotContains(response,'app.notion.com')
        notes=self.client.get('/catalog/').json()['notes']
        self.assertEqual(len(notes),19)
        self.assertTrue(all(n['note'] and n['links'] for n in notes))
        self.assertEqual(len(set(n['id'] for n in notes)),19)
