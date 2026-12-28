from django.test import TestCase
from django.contrib.auth import get_user_model
from .courses import CAT,card
from .models import Enrollment,StudyEntry,Lesson,Profile

class ShowcaseTests(TestCase):
    def setUp(self):
        self.owner=get_user_model().objects.create_user('learner')
        self.other=get_user_model().objects.create_user('peer')
        self.entry=Enrollment.objects.create(owner=self.owner,course='8-01sc')
        self.profile=Profile.objects.create(user=self.owner,name='Alex',public=True)
        self.client.force_login(self.owner)

    def community(self,action,**data):
        return self.client.post('/community/',dict(action=action,**data))

    def test_ownership(self):
        Profile.objects.create(user=self.other,name='Peer',public=True)
        self.client.force_login(self.other)
        self.assertEqual(self.community('showCourse',id=self.entry.course).status_code,404)
        self.assertEqual(self.community('view',username='learner').json()['courses'],[])

    def test_opt_in(self):
        StudyEntry.objects.create(owner=self.owner,course_id26=self.entry.course,title='Private',kind='homework')
        self.assertEqual(self.community('showCourse',id=self.entry.course).status_code,200)
        self.client.logout()
        data=self.community('view',username='learner').json()
        self.assertEqual(data['courses'],[dict(key='8-01sc',shared=True,total=4,done=0)])
        self.assertEqual(data['work'],[])
        self.client.force_login(self.owner)
        self.community('profile',name='Alex')
        self.entry.refresh_from_db()
        self.assertFalse(self.entry.showcase)

    def test_lab_credit(self):
        lab=CAT[self.entry.course]['modules'][0]['lab']
        for owner,stage in [(self.other,'Final'),(self.owner,'Checkpoint'),(self.owner,'Final')]:
            StudyEntry.objects.create(owner=owner,lab=lab,kind='attempt',data={'stage':stage,'score':'3/5'})
            self.assertEqual('0-lab' in card(self.entry)['progress'],owner==self.owner and stage=='Final')
        ids={m['lab'] for c in CAT.values() for m in c['modules'] if m['lab']}
        self.assertEqual(Lesson.objects.filter(pk__in=ids).count(),len(ids))
