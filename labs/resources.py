from .network import tls_context
from django.core.exceptions import ValidationError
import json
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from xml.etree import ElementTree as ET
from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from html import unescape
import re

def parse_feed(raw):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        return []
    items=[]
    root=ET.fromstring(raw)
    for element in root.iter():
        element.tag=element.tag.split('}')[-1]
    for item in root.iter('item'):
        title=(item.findtext('title') or '').strip()
        url=(item.findtext('link') or '').strip()
        link=urlparse(url)
        if link.scheme=='http':
            url='https://'+url[7:]
            link=urlparse(url)
        if title and link.scheme=='https' and link.netloc in ('phys.org','www.phys.org') and url not in [i['url'] for i in items]:
            summary=unescape(re.sub('<[^>]+>', ' ',item.findtext('description','')))
            items.append(dict(summary=' '.join(summary.split())[:650],title=title[:240],url=url,date=(item.findtext('pubDate') or root.findtext('.//lastBuildDate',''))[:32],source='Phys.org'))
    return items[:25]

def articles(request):
    items=cache.get('physics')
    if items is None:
        items=[]
        for url in ('https://phys.org/rss-feed/',):
            try:
                req=Request(url,headers={'User-Agent':'PhysNotes/23 RSS reader','Accept':'application/rss+xml, application/xml, */*'})
                with urlopen(req,timeout=8,context=tls_context()) as res:
                    items=parse_feed(res.read(8000000))
                if items:
                    break
            except (OSError,ValueError,ET.ParseError,LookupError):
                continue
        cache.set('physics',items,600 if items else 60)
        if items:
            cache.set('previous',items,86400)
    return JsonResponse({'items':items or cache.get('previous',[]),'stale':not items})

@never_cache
def college(request):
    if not request.user.is_superuser:return JsonResponse({},status=403)
    return JsonResponse({'entries':notes(False)})

from .models import Lesson,Note

def notes(public):
    return [dict(id=n.pk,group=n.course,title=n.title,note=n.body,url=n.url,private=not public,
                 links=[l.slug for l in n.lessons.all()]) for n in Note.objects.filter(public=public).prefetch_related('lessons')]

from .models import Book
from .expressions import compile_formula

@never_cache
def catalog(request):
    lessons=[]
    for l in Lesson.objects.all():
        row={f.name:getattr(l,f.name) for f in Lesson._meta.fields}
        if l.formula:row['tree']=compile_formula(l)
        lessons.append(row)
    return JsonResponse(dict(lessons=lessons,notes=notes(True),books=list(Book.objects.values())))

def error(message,status=409):
    return JsonResponse({'error':message},status=status)

@require_POST
def graph(request):
    if not request.user.is_staff or not (request.user.has_perm('labs.change_lesson') or request.user.has_perm('labs.add_lesson')):
        return error('Staff only',403)
    try:
        l=Lesson(formula=request.POST['formula'],x_label=request.POST['x_label'],y_label=request.POST['y_label'],
                 lower=float(request.POST['lower']),upper=float(request.POST['upper']),initial=float(request.POST['initial']))
        return JsonResponse({'tree':compile_formula(l)})
    except (ValueError,KeyError,ValidationError):
        return error('Check the formula, bounds and labels.',400)

EXTRA_FEEDS={
    'papers':('https://rss.arxiv.org/rss/cs',{'arxiv.org','www.arxiv.org'},'/abs/'),
}


def reading_items(raw,kind):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():
        return []
    _,hosts,prefix=EXTRA_FEEDS[kind]
    root=ET.fromstring(raw)
    for node in root.iter():
        node.tag=node.tag.split('}')[-1]
    results={}
    for item in root.iter('item'):
        url=item.findtext('link','').strip()
        link=urlparse(url)
        title=item.findtext('title','').strip()
        if not title or link.scheme not in ('http','https') or link.netloc not in hosts or not link.path.startswith(prefix):
            continue
        url='https://'+link.netloc+link.path
        summary=unescape(re.sub('<[^>]+>',' ',item.findtext('description','')))
        if kind=='papers':
            summary=summary.partition('Abstract:')[2].strip() or summary
        results[url]=dict(title=title[:300],url=url,date=(item.findtext('pubDate') or root.findtext('.//lastBuildDate',''))[:32],
                          author=item.findtext('creator','')[:220],summary=' '.join(summary.split())[:700])
    return list(results.values())[:20]


@never_cache
def reading(request,kind):
    name='reading23-'+kind
    rows=cache.get(name)
    if rows is None:
        rows=[]
        try:
            req=Request(EXTRA_FEEDS[kind][0],headers={'User-Agent':'PhysNotes/22 RSS reader'})
            with urlopen(req,timeout=10,context=tls_context()) as res:
                rows=reading_items(res.read(6000000),kind)
        except (OSError,ValueError,ET.ParseError,LookupError):
            pass
        cache.set(name,rows,1800 if rows else 120)
        if rows:
            cache.set(name+'-previous',rows,345600)
    return JsonResponse(dict(items=rows or cache.get(name+'-previous',[]),stale=not rows))
