import json
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase


class WorkspaceTest(TestCase):
    def setUp(self):
        self.a=get_user_model().objects.create_user('learner1')
        self.b=get_user_model().objects.create_user('learner2')
        self.client.force_login(self.a)

    def post(self, action='list', **kw):
        return self.client.post('/study/',dict(action=action, **kw))

    def test_private_edit(self):
        for kind in ('homework','python','experiment','attempt'):
            payload=dict(title='Motion',kind=kind,lab='fall',data=json.dumps({'score':'4/5','stage':'Final'}))
            saved=self.post('save',**payload).json()
            self.assertEqual(self.post('save',id=saved['id'],**payload).status_code,404 if kind=='attempt' else 200)
            self.client.force_login(self.b)
            self.assertEqual(self.post().json()['items'],[])
            self.assertEqual(self.post('save',id=saved['id'],**payload).status_code,404)
            self.client.force_login(self.a)
        self.assertEqual(len(self.post().json()['items']),4)
        self.assertEqual(self.post('save',kind='application',title='Old tracker',data='{}').status_code,400)

    def test_no_user(self):
        self.client.logout()
        self.assertEqual(self.post().status_code,403)
        self.assertEqual(self.post('ask',query='1+2').status_code,403)

    @patch.dict('os.environ',WOLFRAM_APP_ID='dummy')
    @patch('labs.study.urlopen')
    def test_ask(self,fetch):
        fetch.return_value.__enter__.return_value.read.return_value=b'3'
        answer=self.post('ask',query='1+2',title='private')
        self.assertEqual(answer.json(),{'answer':'3'})
        self.assertIn('i=1%2B2',fetch.call_args.args[0])
        self.assertNotIn('private',fetch.call_args.args[0])
        fetch.side_effect=TimeoutError()
        self.assertEqual(self.post('ask',query='test').status_code,502)

    @patch.dict('os.environ',WOLFRAM_APP_ID='')
    def test_configuration(self):
        self.assertEqual(self.post('ask',query='test').status_code,503)

    def test_bad_entry(self):
        self.assertEqual(self.post('save',title='abc',kind='homework',data='[]').status_code,400)

    def test_independent_notebook_and_cells(self):
        examples = [
            ('experiment', {'concept':'Oscillations', 'filename':'spring.csv',
                            'filetext':'t,x\n0,2\n1,4','Hypothesis':r'$F=-kx$'}),
            ('python', {'cells': json.dumps([dict(kind='code',text='a=10'),
                                             dict(kind='code',text='print(a)')])}),
            ('homework', {'Problems':r'Calculate $\\frac{1}{2}mv^2$'}),
        ]
        for kind,doc in examples:
            response=self.post('save',kind=kind,title='Independent',data=json.dumps(doc),lab='')
            self.assertEqual(response.status_code,200)
            row=self.post().json()['items'][0]
            self.assertEqual(row['lab'],'')
            self.assertEqual(row['data'],doc)
        self.client.force_login(self.b)
        self.assertEqual(self.post().json()['items'],[])

    def test_saved_tutor_response_is_private(self):
        fields=dict(kind='response', title='Which equation?',lab='fall',
                    data=json.dumps(dict(question='Which equation?',answer='y=gt²/2',
                                         source='Phys Notes',context='Free fall')))
        pk=self.post('save',**fields).json()['id']
        self.assertEqual(self.post().json()['items'][0]['data']['answer'],'y=gt²/2')
        self.client.force_login(self.b)
        self.assertEqual(self.post().json()['items'],[])
        self.assertEqual(self.post('save',id=pk,**fields).status_code,404)
        self.client.logout()
        self.assertEqual(self.post('save',**fields).status_code,403)

    def test_homework_resource_links(self):
        from .models import Note, StudentNote, StudyEntry
        from .community import snapshot
        compute=StudyEntry.objects.create(owner=self.a,kind='python',title='Solver')
        earlier=StudyEntry.objects.create(owner=self.a,kind='homework',title='Kinematics')
        note=StudentNote.objects.create(owner=self.a,title='Vectors',course='Physics',library=True)
        mine=StudentNote.objects.create(owner=self.a,title='Motion',course='Physics')
        refs=['lab:fall',f'compute:{compute.pk}',f'homework:{earlier.pk}',f'shared:{note.pk}',f'personal:{mine.pk}']
        def save(keys,pk=''):
            payload={'resources':json.dumps(keys),'Problems':'Find x'}
            return self.post('save',kind='homework',title='Set',id=pk,data=json.dumps(payload))
        pk=save(refs).json()['id']
        row=next(x for x in self.post().json()['items'] if x['id']==pk)
        self.assertEqual(json.loads(row['data']['resources']),refs)
        self.assertEqual(snapshot(StudyEntry.objects.get(pk=pk)),{'Problems':'Find x'})
        for invalid in [[f'homework:{pk}'],[f'compute:{earlier.pk}'],['lab:fall']*2,['javascript:alert(1)'],['lab:missing']]:
            self.assertEqual(save(invalid,pk).status_code,400)
        self.assertEqual(save([],pk).status_code,200)
        note.library=False
        note.save()
        self.assertEqual(save([refs[3]]).status_code,400)
        self.client.force_login(self.b)
        self.assertEqual(self.post().json()['personal'],[])
        for key in (refs[1],refs[2],refs[4]):
            self.assertEqual(save([key]).status_code,400)
