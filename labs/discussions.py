from django.db import transaction
from django.db.models import Q, Sum, Count, OuterRef, Subquery, IntegerField, Value
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.core.cache import cache
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .models import Discussion, DiscussionVote, DiscussionReport
from .study import error

TOPICS=['General','Mechanics','Electricity & magnetism','Waves & optics','Thermodynamics','Quantum physics','Relativity','Mathematics','Computing','Courses','Research','Careers']


def annotated(user):
    votes=DiscussionVote.objects.filter(post=OuterRef('pk')).values('post')
    score=votes.annotate(total=Sum('value')).values('total')
    own=Subquery(votes.filter(voter=user).values('value')[:1]) if user.is_authenticated else Value(0)
    return Discussion.objects.select_related('author').annotate(
        score=Coalesce(Subquery(score),0),mine=Coalesce(own,0,output_field=IntegerField()))


def card(x,detail=False):
    if x.hidden or not x.author.is_active:
        return dict(id=x.pk,parent=x.parent_id,removed=True)
    return dict(id=x.pk,parent=x.parent_id,thread=x.thread_id or x.pk,title=x.title,
                topic=x.topic,body=x.body if detail else x.body[:260],author=x.author.username,
                created=x.created.isoformat(),pinned=x.pinned,locked=x.locked,
                score=x.score,mine=x.mine,replies=getattr(x,'reply_count',0))


def limited(user):
    key='discussion-posts-'+str(user.pk)
    cache.add(key,0,60)
    return cache.incr(key)>12


@require_POST
@never_cache
def discussion(request):
    f=request.POST
    action=f.get('action','list')
    user=request.user
    raw=f.get('id','')
    pk=int(raw) if raw.isdecimal() and len(raw)<19 else 0
    rows=annotated(user)
    questions=rows.filter(thread=None,hidden=False,author__is_active=True)
    if action=='list':
        q=f.get('q','').strip()[:120]
        if q:
            questions=questions.filter(Q(title__icontains=q)|Q(body__icontains=q)|Q(author__username__icontains=q))
        if f.get('topic'):questions=questions.filter(topic=f['topic'])
        questions=questions.annotate(reply_count=Count('responses',filter=Q(responses__hidden=False,responses__author__is_active=True)))
        order=f.get('sort')
        if order=='open':questions=questions.filter(reply_count=0)
        if order=='mine':
            if not user.is_authenticated:return error('Sign in first.',403)
            questions=questions.filter(author=user)
        questions=questions.order_by('-pinned','-score' if order=='top' else '-created','-id')
        page=Paginator(questions,15).get_page(f.get('page','1')[:6])
        return JsonResponse(dict(items=[card(x) for x in page],page=page.number,pages=page.paginator.num_pages,
                                 count=page.paginator.count,topics=TOPICS,admin=user.is_superuser))
    if action=='thread':
        root=questions.filter(pk=pk).first()
        if not root:return error('Question unavailable.',404)
        replies=rows.filter(thread=root).order_by('-score','created','pk')
        return JsonResponse(dict(question=card(root,True),replies=[card(x,True) for x in replies],admin=user.is_superuser))
    if not user.is_authenticated:return error('Sign in to participate.',403)
    body=f.get('body','').strip()
    if action in ('ask','reply') and (not 1<=len(body)<=6000 or limited(user)):
        return error('Use 1–6,000 characters and allow a minute between batches of posts.')
    if action=='ask':
        title=f.get('title','').strip()
        topic=f.get('topic','')
        if not 5<=len(title)<=160 or topic not in TOPICS:return error('Enter a question and select a topic.')
        root=Discussion.objects.create(author=user,title=title,body=body,topic=topic)
        return JsonResponse({'id':root.pk})
    with transaction.atomic():
        post=Discussion.objects.select_for_update().filter(pk=pk,hidden=False,author__is_active=True).first()
        if not post:return error('Post unavailable.',404)
        root=post if not post.thread_id else Discussion.objects.select_for_update().filter(pk=post.thread_id,hidden=False,author__is_active=True).first()
        if not root:return error('Question unavailable.',404)
        if action=='report':
            reason=f.get('reason','').strip()
            if not 1<=len(reason)<=300:return error('Describe the issue in up to 300 characters.')
            DiscussionReport.objects.get_or_create(post=post,reporter=user,defaults={'reason':reason})
            return JsonResponse({'ok':True})
        if root.locked:return error('The discussion is locked.',403)
        if action=='reply':
            reply=Discussion.objects.create(author=user,parent=post,thread=root,body=body)
            return JsonResponse({'id':reply.pk})
        if action=='vote' and f.get('value') in ('-1','0','1'):
            if post.author_id==user.pk:return error('You cannot vote on your own post.',403)
            value=int(f['value'])
            if value:DiscussionVote.objects.update_or_create(post=post,voter=user,defaults={'value':value})
            else:DiscussionVote.objects.filter(post=post,voter=user).delete()
            return JsonResponse(card(rows.get(pk=pk)))
    return error('Unknown action.')
