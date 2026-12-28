import json
import secrets
import uuid
from django.conf import settings
from django.db import transaction
from django.http import JsonResponse, Http404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .models import Capstone, Enrollment, Credential, StudyEntry, StudentNote, Profile
from .trivia import pool,tokens
EXTRACT=json.loads((settings.BASE/"questions28.json").read_text())
from .study import error
SEED=json.loads((settings.BASE/"trivia28.json").read_text())

CAT={c['id']:c for c in json.loads((settings.BASE/'courses.json').read_text())}
BANK=json.loads((settings.BASE/'checks.json').read_text())
AWARDS=['Certificate of Completion','Certificate of Proficiency','Certificate of Mastery']
GUIDE=json.loads((settings.BASE/'guide33.json').read_text())
TRACKS=GUIDE['tracks']

def assessment(e,work):
    ms=CAT[e.course]['modules']
    average=sum(e.scores.get(str(i),100 if e.checks.get(str(i)) else 0) for i in range(len(ms)))/len(ms)
    submissions={(w.kind,w.data.get('assignment33')):w.pk for w in work.filter(submitted=True) if valid_work(w)}
    missing=[]
    practice=False
    for i,m in enumerate(ms):
        for j,(title,path) in enumerate(m['sets']+m['experiments'],1):
            kind='experiment' if j>len(m['sets']) else 'homework'
            if f'{i}/{j}' in GUIDE['courses'][e.course]['skip']:continue
            if kind=='homework':practice=True
            if (kind,f'{i}/{j}') not in submissions:
                missing.append([i,j,kind,title])
    if not practice and not any(k=='homework' for k,a in submissions):
        missing.append([0,0,'homework','Independent practice'])
    project=Capstone.objects.filter(enrollment=e).values('report','reviewed','question','analysis','interpretation','feedback').first()
    if project and not project['reviewed']:
        project={'report':project['report'],'reviewed':False}
    return dict(average=average,missing=missing,project=project),list(submissions.values())

def issue(e,name,evidence):
    Credential.objects.get_or_create(enrollment=e,award=name,defaults=dict(token=uuid.uuid4(),evidence=evidence))

RNG=secrets.SystemRandom()


def valid_work(entry):
    d=entry.data
    if entry.kind=='python':
        try:
            cells=json.loads(d.get('cells','[]'))
            return isinstance(cells,list) and any(isinstance(c,dict) and c.get('kind')=='code' and isinstance(c.get('text'),str) and len(c['text'].strip())>=15 for c in cells)
        except (ValueError,RecursionError):
            return False
    required={'homework':['Problems','My solutions'],'experiment':['Research question','Measurements','Conclusion']}
    return entry.kind in required and all(len(d.get(k,'').strip())>=5 for k in required[entry.kind])


def badges(user, public=False):
    rows=Credential.objects.filter(enrollment__owner=user)
    if public:
        rows=rows.filter(public=True)
    return list(rows.values('token','award','issued','public','enrollment__course'))


def completed_labs(user):
    return set(StudyEntry.objects.filter(owner=user,kind='attempt',data__stage='Final').values_list('lab',flat=True))

def parts(m):
    return ['guide']+[str(i) for i in range(len(m['resources']))]+(['lab'] if m.get('lab') else [])

def card(e,finished=None):
    if finished is None:finished=completed_labs(e.owner)
    progress=dict(e.progress)
    for i,m in enumerate(CAT.get(e.course,{}).get('modules',[])):
        if m.get('lab') and m['lab'] in finished:progress[str(i)+'-lab']='completed'
    return dict(progress=progress,checks=e.checks,scores=e.scores)

def public_courses(user,public=False):
    rows=Enrollment.objects.filter(owner=user,course__in=CAT)
    if public:rows=rows.filter(showcase=True)
    finished=completed_labs(user)
    result=[]
    for row in rows:
        ms=CAT[row.course]['modules']
        progress=card(row,finished)['progress']
        done=sum((str(i) in row.scores or bool(row.checks.get(str(i)))) and all(progress.get(f'{i}-{k}')=='completed' for k in parts(m)) for i,m in enumerate(ms))
        result.append(dict(key=row.course,done=done,total=len(ms),shared=row.showcase))
    return result


@never_cache
@require_POST
def courses(request):
    user=request.user
    if not user.is_authenticated:
        return error('Sign in to enroll.',403)
    f=request.POST
    action=f.get('action')
    key=f.get('course','')
    owned=Enrollment.objects.filter(owner=user)
    if action=='list':
        finished=completed_labs(user)
        return JsonResponse({'enrolled':{e.course:card(e,finished) for e in owned if e.course in CAT},'badges':badges(user)})
    if key not in CAT or CAT[key]['phase']>2:
        return error('Course is not open for enrollment.')
    c=CAT[key]
    if action=='enroll':
        owned.get_or_create(owner=user,course=key)
    idx=f.get('module','')
    if action in ('mark','question','grade') and idx not in map(str,range(len(c['modules']))):
        return error('Invalid module.')
    if action=='question':
        if not owned.filter(course=key).exists():return error('Enroll first.',403)
        i=int(idx)
        unit=c['modules'][i]
        prompt,answers=RNG.choice(EXTRACT[key][i])
        topic=tokens(c['title']+' '+unit['name'])-set('introduction course lecture problem assignment principle advanced session chapter'.split())
        if key in BANK:
            prompt,answers=BANK[key][i]
            topic.update(tokens(['calculus derivative integral','vector gradient integral','differential oscillator','matrix eigenvalue','momentum newton projectile','electromagnet magnetic electric','wavelength frequency optics','python programming'][list(BANK).index(key)]))
        quiz=[(prompt,answers,'Phys Notes · '+unit['name'][:80])]
        for source in (pool(),SEED):
            matches=[(q,a,'Open Trivia DB · CC BY-SA 4.0') for q,a in source.items() if topic & tokens(q+' '+a[0])]
            if matches:break
        if matches:quiz.append(RNG.choice(matches))
    with transaction.atomic():
        e=owned.select_for_update().filter(course=key).first()
        if not e:
            return error('Enroll first.',403)
        work=StudyEntry.objects.filter(owner=user,course_id26=key)
        if action=='mark':
            part=f.get('part','')
            options=['guide']+[str(i) for i in range(len(c['modules'][int(idx)]['resources'] if c['modules'] else c['links'] or [None]))]
            if part not in options or f.get('value') not in ('','reviewed','completed'):
                return error('Unknown content.')
            e.progress[idx+'-'+part]=f['value']
            e.save(update_fields=['progress'])
        elif action=='question':
            questions=[]
            expected=[]
            for q,a,src in quiz:
                choices=list(a)
                RNG.shuffle(choices)
                questions.append(dict(prompt=q,choices=choices,source=src))
                expected.append(choices.index(a[0]))
            token=secrets.token_hex(12)
            e.pending[idx]=[token,expected]
            e.save(update_fields=['pending'])
            return JsonResponse(dict(token=token,questions=questions))
        elif action=='grade':
            token,answers=e.pending.get(idx,('',[]))
            if not token or token!=f.get('token'):
                return error('Reload this check.')
            correct=[f.get('answer'+str(i))==str(v) for i,v in enumerate(answers)]
            e.scores[idx]=max(e.scores.get(idx,100 if e.checks.get(idx) else 0),100*sum(correct)/len(correct))
            if all(correct):
                e.checks[idx]=True
            e.pending.pop(idx)
            e.save(update_fields=['pending','checks','scores'])
            return JsonResponse(dict(correct=correct,best=e.scores[idx]))
        elif action=='submit':
            row=work.select_for_update().filter(pk=f.get('entry') if str(f.get('entry')).isdigit() and len(f['entry'])<19 else 0).first()
            if not row or not valid_work(row):
                return error('Complete Problems and My solutions, or Research question, Measurements and Conclusion (5+ characters each), or a code cell (15+ characters).')
            row.submitted=True
            row.save(update_fields=['submitted'])
        elif action=='project':
            report=f.get('report','').strip()
            if not 200<=len(report)<=30000:
                return error('Submit a project report of 200–30,000 characters.')
            if Credential.objects.filter(enrollment=e,award=AWARDS[2]).exists():
                return error('The certified project is locked.')
            old=Capstone.objects.select_for_update().filter(enrollment=e).first()
            if old and not old.reviewed:
                return error('Your report is awaiting review.')
            if old:old.delete()
            Capstone.objects.create(enrollment=e,report=report)
        elif action=='earn':
            name=f.get('award')
            if name not in AWARDS:
                return error('Credential unavailable.')
            level=AWARDS.index(name)
            result,ids=assessment(e,work.select_for_update())
            progress=card(e)['progress']
            for i,m in enumerate(c['modules']):
                if (str(i) not in e.scores and not e.checks.get(str(i))) or any(progress.get(str(i)+'-'+part)!='completed' for part in parts(m)):
                    return error('Complete all materials, assigned lab finals and knowledge checks.')
            if level and (result['average']<80 or result['missing']):
                return error('Reach an 80% average and submit outstanding assignments.')
            project=result['project']
            if level==2 and (not project or not project['reviewed'] or sum(project[k] for k in ('question','analysis','interpretation'))<9):
                return error('A staff-reviewed project score of 9/12 is required.')
            for title in AWARDS[:level+1]:
                issue(e,title,dict(entries=ids,average=result['average']))
            if level:
                qualified=set(Credential.objects.filter(enrollment__owner=user,award=AWARDS[1]).values_list('enrollment__course',flat=True))
                for title,keys in TRACKS.items():
                    if key in keys and qualified.issuperset(keys):
                        issue(owned.get(course=keys[0]),title,dict(courses=keys))
        elif action=='share':
            Credential.objects.filter(enrollment=e,award=f.get('award')).update(public=f.get('show')=='1')
        return JsonResponse(dict(**card(e),**assessment(e,work)[0],work=list(work.values('id','kind','title','submitted')),
            notes=list(StudentNote.objects.filter(owner=user,course_id26=key).values('id','title')),badges=badges(user)))


@never_cache
def verify(request,token):
    badge=Credential.objects.filter(token=token,enrollment__owner__is_active=True).select_related('enrollment__owner').first()
    if not badge:
        raise Http404
    owner=badge.enrollment.owner
    p=Profile.objects.filter(user=owner).first()
    if request.user!=owner and not (badge.public and p and p.public):
        raise Http404
    from django.shortcuts import render
    return render(request,'certificate.html',dict(name=p.name if p else owner.username,course=' · '.join(CAT[k]['title'] for k in badge.evidence.get('courses',[badge.enrollment.course])),badge=badge))


@never_cache
def materials(request,key,file=None):
    from django.http import FileResponse
    if key not in CAT:
        raise Http404
    root=settings.COURSE_ROOT/key
    index=root/'index.json'
    docs=json.loads(index.read_text()) if index.exists() else {}
    if not file:
        return JsonResponse({'files':list(docs.items())})
    if file not in docs or not (root/file).is_file():
        raise Http404
    name=docs[file].split('/')[-1]
    if name.lower().endswith('.pdf') and request.GET.get('view')=='1':
        response=FileResponse((root/file).open('rb'),content_type='application/pdf',filename=name)
        response['X-Frame-Options']='SAMEORIGIN'
        response['X-Content-Type-Options']='nosniff'
        return response
    response=FileResponse((root/file).open('rb'),as_attachment=True,filename=name,content_type='application/octet-stream')
    response['Content-Security-Policy']="sandbox; default-src 'none'"
    response['X-Content-Type-Options']='nosniff'
    return response
