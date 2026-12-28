import json
import os
import re
from urllib.parse import urlencode
from urllib.request import urlopen
from django.core.cache import cache
from django.http import JsonResponse
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django.db import transaction
from .reviews import pdf_bytes
from .models import Enrollment, StudyEntry, Lesson, HomeworkPDF, Note, StudentNote


def error(msg, status=400):
    return JsonResponse({'error': msg}, status=status)


def wolfram(user, query):
    key = os.getenv('WOLFRAM_APP_ID')
    if not key:
        return error('Wolfram|Alpha is not configured. Use the external link below.', 503)
    if not 1 <= len(query) <= 900:
        return error('Enter up to 900 characters.')
    bucket = f'wa-{user.pk}'
    cache.add(bucket, 0, 60)
    if cache.incr(bucket) > 10:
        return error('Please wait a minute before asking again.', 429)
    url = 'https://api.wolframalpha.com/v1/result?' + urlencode({'appid':key,'i':query})
    try:
        with urlopen(url, timeout=12) as response:
            answer = response.read(12000).decode().strip()
    except (OSError, ValueError):
        return error('No answer received. Try one equation with explicit units.', 502)
    return JsonResponse({'answer':answer})


def valid_resources(raw, user, current):
    try:
        keys = json.loads(raw)
    except (ValueError, RecursionError):
        return False
    if not isinstance(keys, list) or len(keys) > 40:
        return False
    groups = {}
    for key in keys:
        if not isinstance(key, str):
            return False
        kind, _, value = key.partition(':')
        if kind == 'lab':
            if not re.fullmatch('[A-Za-z0-9_-]{1,50}', value):
                return False
        elif kind not in ('shared','personal','compute','homework','report') or not re.fullmatch('[1-9][0-9]{0,17}',value):
            return False
        if kind == 'homework' and value == current:
            return False
        groups.setdefault(kind,set()).add(value)
    sources = {
        'lab': Lesson.objects.all(),
        'shared': StudentNote.objects.filter(library=True,owner__is_active=True),
        'personal': StudentNote.objects.filter(owner=user),
        'report': StudyEntry.objects.filter(owner=user,kind='experiment'),
        'compute': StudyEntry.objects.filter(owner=user,kind='python'),
        'homework': StudyEntry.objects.filter(owner=user,kind='homework'),
    }
    return len(keys)==len(set(keys)) and all(
        sources[k].filter(pk__in=ids).count()==len(ids) for k,ids in groups.items()
    )


@never_cache
@require_POST
def study(request):
    if not request.user.is_authenticated:
        return error('Sign in to use your workspace.', 403)
    form = request.POST
    action = form.get('action')
    if action == 'ask':
        return wolfram(request.user, form.get('query','').strip())
    entries = StudyEntry.objects.filter(owner=request.user)
    if action == 'save':
        kind = form.get('kind')
        course=form.get('courseKey','')
        if course and (kind not in ('python','homework','experiment') or not Enrollment.objects.filter(owner=request.user,course=course).exists()):
            return error('Enroll first.',403)
        title = form.get('title','').strip()
        lab = form.get('lab','')
        raw = form.get('data','')
        if kind not in ('attempt','homework','experiment','python','response') or not 1<=len(title)<=160 or len(raw)>60000:
            return error('Check the title and keep your document under 60,000 characters.')
        if lab and not Lesson.objects.filter(pk=lab).exists():
            return error('Unknown lab.')
        try:
            data = json.loads(raw)
        except (ValueError,RecursionError):
            return error('Invalid document.')
        if not isinstance(data,dict) or not all(isinstance(v,str) for v in data.values()):
            return error('Invalid fields.')
        if kind=='homework' and 'resources' in data and not valid_resources(data['resources'],request.user,form.get('id','').lstrip('0')):
            return error('Review your links. A resource is unavailable or the list is invalid.')
        if kind=='attempt' and (not lab or not re.fullmatch(r'\d{1,3}/\d{1,3}',data.get('score',''))):
            return error('Invalid score.')
        pdf=None
        if 'pdf' in request.FILES:
            if kind!='homework':
                return error('PDF attachments require a practice problem set.')
            try:
                pdf=pdf_bytes(request.FILES['pdf'])
            except ValueError as exc:
                return error(str(exc))
        with transaction.atomic():
            pk = form.get('id','')
            if pk:
                if re.fullmatch('[0-9]{1,18}',pk):
                    prior=entries.select_for_update().filter(pk=pk,kind=kind).first()
                    if prior and prior.data.get('assignment33'):
                        data['assignment33']=prior.data['assignment33']
                if not re.fullmatch('[0-9]{1,18}',pk) or kind=='attempt' or not entries.filter(pk=pk, kind=kind).update(title=title,lab=lab,data=data,submitted=False,updated=now()):
                    return error('Document unavailable.',404)
            else:
                pk = entries.create(owner=request.user,course_id26=course,kind=kind,title=title,lab=lab,data=data).pk
            if pdf is not None:
                HomeworkPDF.objects.update_or_create(entry_id=pk,defaults={'content':pdf})
            elif kind=='homework' and form.get('remove_pdf')=='1':
                HomeworkPDF.objects.filter(entry_id=pk).delete()
        return JsonResponse({'id':int(pk)})
    if action != 'list':
        return error('Unknown action.')
    return JsonResponse({'personal':list(StudentNote.objects.filter(owner=request.user).values('id','title','course')),'items':list(entries.order_by('-updated').values('id','kind','title','lab','data','updated','course_id26'))})
