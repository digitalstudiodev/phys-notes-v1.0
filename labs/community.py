from django.views.decorators.debug import sensitive_post_parameters
import json
from urllib.parse import urlsplit
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from .study import valid_resources
from django.core.serializers.json import DjangoJSONEncoder
import io
import zipfile
from xml.etree import ElementTree as ET

from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse, HttpResponse, Http404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_GET
from .models import Enrollment, Credential, Profile, Mentorship, Publication, StudentNote, StudyEntry, HomeworkPDF
from .reviews import pdf_bytes, fail

FIELDS = {'headline':140,'education':900,'experience':1800,'about':1500,
          'skills':500,'interests':500,'mentoring':500}
WEBSITES={'github':('github.com','www.github.com'),'linkedin':('linkedin.com','www.linkedin.com'),'website':(),'projectSite':()}
FIELDS.update(dict.fromkeys(WEBSITES,500))
VISIBLE = {'python':['cells'],'homework':['Problems','My solutions'],
           'experiment':['concept','Research question','Hypothesis','Procedure','Measurements','Uncertainty','Conclusion']}


def profile_card(p, viewer):
    return dict(id=p.pk,username=p.user.username,photo=p.photo,name=p.name,details=p.details,mentor=p.mentor,seeking=p.seeking,
                mine=bool(viewer and viewer.pk==p.pk),
                following=bool(viewer and viewer.following.filter(pk=p.pk).exists()),
                followers=p.followers.count())


def snapshot(entry):
    return {k:entry.data[k] for k in VISIBLE[entry.kind] if entry.data.get(k,'').strip()}


@sensitive_post_parameters('apiKey','currentPassword','code')
@never_cache
@require_POST
@transaction.atomic
def community(request):
    from .courses import badges, public_courses,CAT
    form=request.POST
    action=form.get('action')
    raw=form.get('id','')
    pk=int(raw) if raw.isdecimal() and len(raw)<=18 else 0
    user=request.user
    me=None
    if user.is_authenticated:
        me,_=Profile.objects.get_or_create(user=user,defaults={'name':user.get_username()[:100]})
    visible=Profile.objects.select_related("user").filter(public=True,user__is_active=True)
    if action=='library':
        notes=StudentNote.objects.filter(library=True,owner__is_active=True).order_by('-updated')
        return JsonResponse({'notes':list(notes.values('id','title','course','extension','latex'))})
    if action=='browse':
        return JsonResponse({'profiles':[profile_card(p,me) for p in visible.order_by('name')]})
    if action=='view':
        p=visible.filter(user__username=form['username']).first() if 'username' in form else visible.filter(pk=pk).first()
        if not p:
            return fail('Profile is private or unavailable.',404)
        papers=Publication.objects.filter(entry__owner=p.user,entry__kind__in=VISIBLE).order_by('-updated')
        work=list(papers.values('id','title','body','entry__kind','updated','entry__course_id26'))
        files=set(papers.filter(pdf__isnull=False).values_list('id',flat=True))
        for item in work:
            item['pdf']=item['id'] in files
        for n in StudentNote.objects.filter(owner=p.user,published=True).defer('content'):
            work.append(dict(id=n.pk,title=n.title,entry__kind='note',entry__course_id26=n.course_id26,updated=n.updated,
                             body={'Course':n.course,'Notes':n.latex},extension=n.extension))
        return JsonResponse(dict(profile=profile_card(p,me),credentials=badges(p.user,True),courses=public_courses(p.user,True),work=work))
    if not me:
        return fail('Sign in to continue.',403)
    if action in ('settings','updateAccount','updateKey','notifications','loginMethod'):
        from .preferences import preferences
        return preferences(request,Profile.objects.select_for_update().get(pk=me.pk))
    if action in ('showCourse','hideCourse'):
        if action=='showCourse' and not Profile.objects.select_for_update().get(pk=me.pk).public:
            return fail('Publish your profile first.')
        if raw not in CAT or not Enrollment.objects.filter(owner=user,course=raw).update(showcase=action=='showCourse'):
            return fail('Course unavailable.',404)
        return JsonResponse({'ok':True})
    if action=='mine':
        pairs=Mentorship.objects.filter(Q(student=me)|Q(mentor=me)).select_related('student','mentor')
        return JsonResponse(dict(profile=profile_card(me,me),credentials=badges(user),courses=public_courses(user),public=me.public,
            following=list(me.following.filter(public=True,user__is_active=True).values('pk','name','user__username')),
            followers=[dict(pk=x.pk,name=x.name,public=x.public,user__username=x.user.username if x.public else '') for x in me.followers.select_related('user')],
            notes=list(StudentNote.objects.filter(owner=user).values('id','title','course','extension','published')),
            pdfs=list(HomeworkPDF.objects.filter(entry__owner=user).values_list('entry_id',flat=True)),
            published=list(Publication.objects.filter(entry__owner=user).values_list('entry_id',flat=True)),
            pairs=[dict(id=x.pk,goal=x.goal,incoming=x.mentor_id==me.pk,accepted=x.accepted,
                        name=x.student.name if x.mentor_id==me.pk else x.mentor.name) for x in pairs]))
    if action=='profile':
        name=form.get('name','').strip()
        public=form.get('public')=='1'
        mentor=form.get('mentor')=='1'
        seeking=form.get('seeking')=='1'
        if not 1<=len(name)<=100 or any(len(form.get(k,''))>limit for k,limit in FIELDS.items()):
            return fail('Check the name and field lengths.')
        for field,hosts in WEBSITES.items():
            link=form.get(field,'').strip()
            if not link:
                continue
            try:
                URLValidator(schemes=['https'])(link)
                parsed=urlsplit(link)
                if parsed.username is not None or (hosts and parsed.hostname not in hosts):
                    raise ValueError
            except (ValueError,ValidationError):
                return fail('Use a valid HTTPS address for '+field+'.')
        if mentor and not public:
            return fail('Publish your profile before joining the mentor directory.')
        with transaction.atomic():
            me.name=name
            try:
                sections=json.loads(form.get('sections','{}'))
                if not isinstance(sections,dict) or set(sections)-{'Education','Experience','Publications','Projects','Certifications','Awards','Volunteering'}:
                    raise ValueError
                for rows in sections.values():
                    if not isinstance(rows,list) or len(rows)>20:
                        raise ValueError
                    for row in rows:
                        if not isinstance(row,list) or len(row)!=5 or not all(isinstance(x,str) and len(x)<=1000 for x in row) or not row[0].strip() or (row[4] and not row[4].startswith('https://')):
                            raise ValueError
            except (ValueError,RecursionError):
                return fail('Check profile entries. Use HTTPS links and at most 20 entries per section.')
            me.details={k:form.get(k,'').strip() for k in FIELDS}
            me.details["sections"]=sections
            me.public=public
            me.mentor=mentor
            me.seeking=seeking
            me.save()
            if not mentor:
                me.requests_in.all().delete()
            if not seeking:
                me.requests_out.all().delete()
            if not public:
                Enrollment.objects.filter(owner=user).update(showcase=False)
                Credential.objects.filter(enrollment__owner=user).update(public=False)
                Publication.objects.filter(entry__owner=user).delete()
                StudentNote.objects.filter(owner=user).update(published=False)
        return JsonResponse({'ok':True})
    if action in ('shareNote','hideNote'):
        with transaction.atomic():
            if action=='shareNote' and not Profile.objects.select_for_update().get(pk=me.pk).public:
                return fail('Publish your profile first.')
            if not StudentNote.objects.filter(owner=user,pk=pk).update(published=action=='shareNote'):
                return fail('Note unavailable.',404)
        return JsonResponse({'ok':True})
    if action in ('publish','withdraw'):
        entry=StudyEntry.objects.select_for_update().filter(owner=user,pk=pk,kind__in=VISIBLE).first()
        if not entry or (entry.kind=='python' and not entry.course_id26):
            return fail('Work unavailable.',404)
        if action=='withdraw':
            Publication.objects.filter(entry=entry).delete()
        else:
            if not Profile.objects.select_for_update().get(pk=me.pk).public:
                return fail('Publish your profile first.')
            body=snapshot(entry)
            pdf=None
            if form.get('include')=='1':
                if entry.kind=='homework':
                    pdf=HomeworkPDF.objects.filter(entry=entry).values_list('content',flat=True).first()
                    if not pdf:
                        return fail('PDF unavailable.')
                elif entry.data.get('filetext'):
                    body.update(filename=entry.data.get('filename','Data'),filetext=entry.data['filetext'])
            if not pdf and not any(v for k,v in body.items() if k!='concept'):
                return fail('Add some written work first.')
            if form.get('version')!=DjangoJSONEncoder().default(entry.updated):
                return fail('Your draft has changed. Reload and review the latest version.',409)
            Publication.objects.update_or_create(entry=entry,defaults={'title':entry.title,'body':body,'pdf':pdf})
        return JsonResponse({'ok':True})
    if action in ('accept','end'):
        pair=Mentorship.objects.filter(Q(mentor=me)|Q(student=me),pk=pk).first()
        if not pair:
            return fail('Request unavailable.',404)
        if action=='end':
            pair.delete()
        elif pair.mentor_id==me.pk:
            Mentorship.objects.filter(pk=pk).update(accepted=True)
        else:
            return fail('Only the mentor can accept.',403)
        return JsonResponse({'ok':True})
    if action=='unfollow':
        me.following.remove(pk)
        return JsonResponse({'ok':True})
    target=visible.exclude(pk=me.pk).filter(pk=pk).first()
    if not target:
        return fail('Member unavailable.',404)
    if action=='follow':
        me.following.add(target)
    elif action=='request':
        goal=form.get('goal','').strip()
        if not target.mentor or not me.seeking or not 1<=len(goal)<=500:
            return fail('Opt in as a mentee in My profile, then enter a goal.')
        _,created=Mentorship.objects.get_or_create(mentor=target,student=me,defaults={'goal':goal})
        if not created:
            return fail('You already have a request or match with this mentor.',409)
    else:
        return fail('Unknown action.')
    return JsonResponse({'ok':True})


def word_document(upload):
    if upload.size>5_000_000 or not upload.name.lower().endswith('.docx'):
        raise ValueError
    data=upload.read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names=z.namelist()
        if len(names)>1000 or len(names)!=len(set(names)) or any('vbaproject' in n.lower() for n in names):
            raise ValueError
        for filename,root in [('word/document.xml','document'),('[Content_Types].xml','Types')]:
            if z.getinfo(filename).file_size>8_000_000:
                raise ValueError
            xml=z.read(filename)
            if b'<!DOCTYPE' in xml.upper() or not ET.fromstring(xml).tag.endswith('}'+root):
                raise ValueError
            if root=='Types' and b'wordprocessingml.document.main+xml' not in xml:
                raise ValueError
    return data


@never_cache
@require_POST
def student_notes(request):
    if not request.user.is_authenticated:
        return fail('Sign in to save notes.',403)
    notes=StudentNote.objects.filter(owner=request.user)
    form=request.POST
    action=form.get('action')
    if action=='list':
        return JsonResponse({'notes':list(notes.order_by('-updated').values('id','title','course','latex','extension','updated','library','resources','course_id26','published'))})
    if action in ('listNote','unlistNote','links'):
        raw=form.get('id','')
        if not raw.isdecimal() or len(raw)>18:
            return fail('Invalid note.')
        changes={'library':action=='listNote'}
        if action=='links':
            links=form.get('resources','[]')
            if not valid_resources(links,request.user,''):
                return fail('Check linked resources.')
            changes={'resources':json.loads(links)}
        if not notes.filter(pk=raw).update(**changes):
            return fail('Note unavailable.',404)
        return JsonResponse({'ok':True})
    if action=='delete':
        raw=form.get('id','')
        if not raw.isdecimal() or len(raw)>18 or not notes.filter(pk=raw).delete()[0]:
            return fail('Note unavailable.',404)
        return JsonResponse({'ok':True})
    title=form.get('title','').strip()
    course=form.get('course','').strip()
    latex=form.get('latex','').strip()
    files=request.FILES.getlist('document')
    if action!='save' or not 1<=len(title)<=160 or not 1<=len(course)<=100 or len(latex)>60000:
        return fail('Enter a title and course. Notes can contain up to 60,000 characters.')
    links=form.get('resources','[]')
    if not valid_resources(links,request.user,''):
        return fail('Check linked resources.')
    if len(files)>1 or not (files or latex) or len(request.FILES)>len(files):
        return fail('Enter text or attach a PDF or DOCX.')
    ext=''
    data=b''
    if files:
        upload=files[0]
        ext=upload.name.lower().split('.')[-1]
        try:
            data=pdf_bytes(upload) if ext=='pdf' else word_document(upload)
        except (ValueError,zipfile.BadZipFile,KeyError,RuntimeError,ET.ParseError,EOFError,OSError):
            return fail('Select a valid PDF or Word .docx file up to 5 MB.')
    key=form.get('courseKey','')
    if key and not Enrollment.objects.filter(owner=request.user,course=key).exists():
        return fail('Enroll first.',403)
    note=StudentNote.objects.create(course_id26=key,resources=json.loads(links),owner=request.user,title=title,course=course,latex=latex,content=data,extension=ext)
    return JsonResponse({'id':note.pk})


@never_cache
@require_GET
def download_note(request,pk):
    if not request.user.is_authenticated:
        raise Http404
    note=StudentNote.objects.filter(owner=request.user,pk=pk).first()
    if not note:
        raise Http404
    ext=note.extension or 'tex'
    types={'pdf':'application/pdf','tex':'text/plain','docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
    response=HttpResponse(bytes(note.content) if note.extension else note.latex,content_type=types[ext])
    response['Content-Disposition']=f'attachment; filename="note-{pk}.{ext}"'
    response['X-Content-Type-Options']='nosniff'
    response['Content-Security-Policy']="sandbox; default-src 'none'"
    return response


@never_cache
@require_GET
def portfolio_file(request,kind,pk):
    if kind in ('note','library'):
        visible={'library':True} if kind=='library' else {'published':True,'owner__profile__public':True}
        note=StudentNote.objects.filter(pk=pk,owner__is_active=True,**visible).first()
        if not note or note.extension not in ('pdf','docx'):
            raise Http404
        ext,content=note.extension,note.content
    elif kind=='homework':
        ext='pdf'
        content=Publication.objects.filter(pk=pk,entry__kind='homework',entry__owner__profile__public=True,
                                           entry__owner__is_active=True).values_list('pdf',flat=True).first()
        if not content:
            raise Http404
    else:
        raise Http404
    response=HttpResponse(bytes(content),content_type='application/pdf' if ext=='pdf' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
    response['Content-Disposition']=f'attachment; filename="{kind}-{pk}.{ext}"'
    response['X-Content-Type-Options']='nosniff'
    response['Content-Security-Policy']="sandbox; default-src 'none'"
    return response
