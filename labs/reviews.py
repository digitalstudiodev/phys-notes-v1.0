from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.http import HttpResponse, JsonResponse, Http404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from .models import Resume, Feedback, HomeworkPDF


def fail(message, status=400):
    return JsonResponse({'error':message},status=status)


def pdf_bytes(upload):
    if not upload or upload.size > 5_000_000 or not upload.name.lower().endswith('.pdf'):
        raise ValueError('Choose a PDF up to 5 MB.')
    data=upload.read()
    if not data.startswith(b'%PDF-') or b'%%EOF' not in data[-2048:]:
        raise ValueError('The file does not appear to be a complete PDF.')
    return data


def access(user):
    return Q(owner=user) | (Q(closed=False,comment_count__lt=10) &
                           (Q(community=True)|Q(invited=user)))


@never_cache
@require_GET
def document(request,kind,pk):
    user=request.user
    if not user.is_authenticated:
        raise Http404
    if kind=='homework':
        files=HomeworkPDF.objects.filter(entry_id=pk,entry__owner=user,entry__kind='homework')
    elif kind=='resume':
        files=Resume.objects.filter(access(user),pk=pk)
    else:
        raise Http404
    content=files.values_list('content',flat=True).first()
    if not content:
        raise Http404
    response=HttpResponse(bytes(content),content_type='application/pdf')
    response['Content-Disposition']=f'attachment; filename="{kind}-{pk}.pdf"'
    response['X-Content-Type-Options']='nosniff'
    response['Content-Security-Policy']="sandbox; default-src 'none'"
    return response


@never_cache
@require_POST
def reviews(request):
    user=request.user
    if not user.is_authenticated:
        return fail('Please sign in.',403)
    form=request.POST
    action=form.get('action')
    if action=='list':
        rows=[]
        docs=Resume.objects.filter(access(user)).distinct().defer('content').select_related('owner').order_by('-created')
        for doc in docs:
            mine=doc.owner_id==user.pk
            row=dict(id=doc.pk,title=doc.title,owner=doc.owner.username,mine=mine,
                     community=doc.community,closed=doc.closed,count=doc.comment_count,created=doc.created)
            if mine:
                row['invited']=list(doc.invited.values_list('username',flat=True))
                row['comments']=[dict(author=c.author.username if c.author else 'Former member',body=c.body,created=c.created)
                                 for c in doc.feedback_set.select_related('author').order_by('-created')]
            else:
                row['invitation']=doc.invited.filter(pk=user.pk).exists()
            rows.append(row)
        return JsonResponse({'rows':rows})
    if action in ('create','invite'):
        name=form.get('username','').strip()
        target=get_user_model().objects.filter(username=name,is_active=True).exclude(pk=user.pk).first() if name else None
        if (name or action=='invite') and not target:
            return fail('Enter another active member’s exact username.')
    if action=='create':
        title=form.get('title','').strip()
        if not 1<=len(title)<=140:
            return fail('Add a title up to 140 characters.')
        try:
            content=pdf_bytes(request.FILES.get('pdf'))
        except ValueError as exc:
            return fail(str(exc))
        with transaction.atomic():
            doc=Resume.objects.create(owner=user,content=content,title=title,community=form.get('community')=='1')
            if target:
                doc.invited.add(target)
        return JsonResponse({'id':doc.pk})
    pk=form.get('id','')
    if not pk.isdecimal() or len(pk)>18:
        return fail('Invalid request.')
    if action=='comment':
        body=form.get('body','').strip()
        if not 1<=len(body)<=3000:
            return fail('Enter feedback up to 3,000 characters.')
        with transaction.atomic():
            eligible=Resume.objects.filter(access(user),pk=pk).exclude(owner=user)
            if not Resume.objects.filter(pk__in=eligible.values('pk'),comment_count__lt=10,closed=False).update(comment_count=F('comment_count')+1):
                return fail('Review closed, full or unavailable.',409)
            Feedback.objects.create(resume_id=pk,author=user,body=body)
        return JsonResponse({'sent':True})
    doc=Resume.objects.filter(pk=pk,owner=user).defer('content').first()
    if not doc:
        return fail('Unavailable.',404)
    if action=='close':
        doc.closed=True
        doc.save(update_fields=['closed'])
    elif action=='invite' and not doc.closed and doc.comment_count<10:
        doc.invited.add(target)
    elif action=='delete':
        doc.delete()
    else:
        return fail('Unavailable.')
    return JsonResponse({'ok':True})
