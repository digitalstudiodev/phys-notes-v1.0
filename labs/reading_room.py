import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode,urlparse
from urllib.request import Request,urlopen
from xml.etree import ElementTree as ET
from bs4 import BeautifulSoup
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q,Count
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from .models import ReadingSource,SavedReading,ReadingMark
from .network import tls_context
from .resources import parse_feed
from .study import error
from .accounts import notify

FEEDS=['https://phys.org/rss-feed/']+['https://phys.org/rss-feed/physics-news/'+x+'/' for x in ('quantum-physics','optics-photonics','particle-nuclear','physics','biophysics')]
ARX=r'(?:[0-9]{4}\.[0-9]{4,5}|[a-zA-Z.-]+/[0-9]{7})(?:v[0-9]+)?'
FIELDS=('id','provider','url','title','summary','author','date')
COLORS=('gold','mint','blue','rose')


def download(url):
    req=Request(url,headers={'User-Agent':'PhysNotes/36 (+https://www.phys-notes.com)'})
    with urlopen(req,timeout=6,context=tls_context()) as r:
        if urlparse(r.geturl()).hostname!=urlparse(url).hostname:raise ValueError
        return r.read(6000000)


def papers(raw):
    if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():return []
    rows=[]
    for e in ET.fromstring(raw).findall('{*}entry'):
        uid=e.findtext('{*}id','').split('/abs/')[-1].strip()
        if not re.fullmatch(ARX,uid):continue
        rows.append(dict(url='https://arxiv.org/abs/'+uid,title=' '.join(e.findtext('{*}title','').split()),
            summary=' '.join(e.findtext('{*}summary','').split()),date=e.findtext('{*}published','')[:10],
            author=', '.join(a.text for a in e.findall('{*}author/{*}name') if a.text)))
    return rows


def store(rows,provider):
    items=[]
    for row in rows:
        url=row['url']
        if not row['title'] or not row['summary'] or len(url)>700:continue
        if provider=='Phys.org' and not re.fullmatch(r'https://(?:www\.)?phys\.org/news/[A-Za-z0-9._/-]+\.html',url):continue
        item,_=ReadingSource.objects.get_or_create(url=url,defaults=dict(provider=provider,**{k:row.get(k,'') for k in ('title','author','summary','date')}))
        items.append(item.pk)
    return items


def feed(url):
    try:return parse_feed(download(url))
    except (ValueError,OSError,ET.ParseError,LookupError):return []


def news():
    if not cache.add('news36',True,900):return
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=[r for group in pool.map(feed,FEEDS) for r in group]
    if not rows:cache.set('news36',False,60)
    store(rows,'Phys.org')


def recent_papers():
    """Use arXiv's recent physics list even on days the RSS channel is empty."""
    key='arxiv-recent46'
    ids=cache.get(key)
    if ids is not None:return ids
    try:
        doc=BeautifulSoup(download('https://arxiv.org/list/physics/recent'),'html.parser')
        rows=[]
        for dt in doc.select('dl#articles dt'):
            a=dt.select_one('a[href^="/abs/"]')
            dd=dt.find_next_sibling('dd')
            if not a or not dd:continue
            uid=a['href'][5:]
            title=dd.select_one('.list-title')
            if not re.fullmatch(ARX,uid) or not title:continue
            subject=dd.select_one('.list-subjects')
            date=dt.find_previous('h3')
            rows.append(dict(url='https://arxiv.org/abs/'+uid,title=title.get_text(' ',strip=True).removeprefix('Title:').strip(),
                author=', '.join(x.get_text(strip=True) for x in dd.select('.list-authors a')),
                date=date.get_text(strip=True).split(' (')[0][:70] if date else '',
                summary=subject.get_text(' ',strip=True) if subject else 'Open the original for the abstract.'))
        ids=store(rows,'arXiv')
        cache.set(key,ids,3600 if ids else 120)
        return ids
    except (OSError,ValueError,LookupError):
        return []


def abstract_record(uid):
    if not re.fullmatch(ARX,uid):return None
    url='https://arxiv.org/abs/'+uid
    cached=ReadingSource.objects.filter(url=url).first()
    if cached and not cached.summary.startswith('Subjects:'):return cached
    try:
        doc=BeautifulSoup(download(url),'html.parser')
        title=doc.select_one('h1.title')
        abstract=doc.select_one('blockquote.abstract')
        if not title or not abstract:return cached
        date=doc.select_one('meta[name=citation_date]')
        attrs=dict(title=title.get_text(' ',strip=True).removeprefix('Title:').strip(),
                   author=', '.join(a.get_text(strip=True) for a in doc.select('div.authors a')),
                   date=date.get('content','')[:60] if date else '',
                   summary=abstract.get_text(' ',strip=True).removeprefix('Abstract:').strip())
        if cached:
            if not SavedReading.objects.filter(source=cached).exists():
                ReadingSource.objects.filter(pk=cached.pk).update(**attrs)
                cached.refresh_from_db()
            return cached
        return ReadingSource.objects.get_or_create(url=url,defaults=dict(provider='arXiv',**attrs))[0]
    except (OSError,ValueError,LookupError):
        return cached


def query_papers(q,page):
    if re.fullmatch(ARX,q):
        if page:return []
        record=abstract_record(q)
        if record:return [{k:getattr(record,k) for k in FIELDS}]
    from hashlib import sha256
    key='arxiv46-'+sha256((str(page)+':'+q).encode()).hexdigest()
    ids=cache.get(key)
    if ids is None:
        if not cache.add('arxiv36busy',True,30):return None
        try:
            term=' AND '.join('all:'+x for x in q.replace('"','').split()) if q else 'cat:physics.* OR cat:quant-ph OR cat:astro-ph.* OR cat:cs.*'
            params=dict(search_query=term,start=page*12,max_results=12,sortBy='relevance' if q else 'submittedDate',sortOrder='descending')
            if re.fullmatch(ARX,q):params=dict(id_list=q)
            rows=papers(download('https://export.arxiv.org/api/query?'+urlencode(params)))
            ids=store(rows,'arXiv')
            if not ids:return None
            cache.set(key,ids,1800)
        except (ValueError,OSError,ET.ParseError,LookupError):return None
        finally:cache.set('arxiv36busy',True,3)
    found={x['id']:x for x in ReadingSource.objects.filter(pk__in=ids).values(*FIELDS)}
    return [found[i] for i in ids if i in found]


def search(request):
    f=request.POST
    q=' '.join(f.get('q','').split())[:160]
    direct=re.fullmatch(r'https?://(?:www\.)?arxiv\.org/(?:abs|pdf|html)/('+ARX+r')(?:\.pdf)?/?(?:[?#].*)?',q)
    if direct:q=direct.group(1)
    elif q.lower().startswith('arxiv:'):q=q[6:].strip()
    page=int(f['page']) if re.fullmatch('[0-9]{1,2}',f.get('page','')) else 0
    source=f.get('source')
    if source not in ('arXiv','Phys.org','saved'):return error('Choose a reading source.')
    user=request.user
    saved=SavedReading.objects.filter(owner=user) if user.is_authenticated else SavedReading.objects.none()
    warning=''
    if source=='arXiv':
        rows=query_papers(q,page)
        if rows is None:
            recent_papers()
            warning='No live API matches available. Searching recent and previously indexed arXiv papers.'
    if source!='arXiv' or warning:
        data=ReadingSource.objects.all()
        if source=='saved':
            data=data.filter(savedreading__owner=user).order_by('-savedreading__created') if user.is_authenticated else data.none()
        else:
            if source=='Phys.org':
                news()
                if not cache.get('news36'):warning='Phys.org is unavailable. Showing previously indexed stories.'
            data=data.filter(provider=source).order_by('-added')
        for word in q.split()[:12]:
            matches=Q(title__icontains=word)|Q(author__icontains=word)|Q(summary__icontains=word)|Q(url__icontains=word)
            if source=='saved':matches|=Q(content__icontains=word)
            data=data.filter(matches)
        rows=list(data.values(*FIELDS)[12*page:12*page+12])
    counts=dict(saved.annotate(count=Count('marks')).values_list('source_id','count'))
    for x in rows:x.update(saved=x['id'] in counts,count=counts.get(x['id'],0))
    return JsonResponse(dict(items=rows,warning=warning,total=len(counts)))


def extract(item):
    if item.content or not cache.add('extract36-'+str(item.pk),True,600):return
    try:
        soup=BeautifulSoup(download(item.url),'html.parser')
        ispaper=item.provider=='arXiv'
        link=soup.select_one('.abs-license a[href]') if ispaper else soup.select_one('article a[rel~=license],head link[rel~=license]')
        if not link:return
        license_url=link.get('href','').replace('http://','https://')
        if not re.fullmatch(r'https://creativecommons.org/(?:licenses/by/[234]\.0|publicdomain/zero/1\.0)/?',license_url):return
        if ispaper:
            soup=BeautifulSoup(download(item.url.replace('/abs/','/html/')),'html.parser')
            root=soup.select_one('article.ltx_document,article')
        else:
            root=soup.select_one('article .article-main,article [itemprop=articleBody]')
        if not root:return
        for tag in root.select('script,style,nav,aside,footer,.ltx_abstract,.ltx_bibliography,.copyright,.ad'):tag.decompose()
        for math in root.select('math[alttext]'):math.replace_with(math['alttext'])
        selector='h2,h3,h4,p,figcaption,pre,tr,.ltx_equation,li' if ispaper else 'h2,h3,h4,p'
        parts=[]; headings=[]
        for t in root.select(selector):
            if t.find_parent(['tr','figcaption','pre','li']) or t.find_parent(class_='ltx_equation'):continue
            text=' '.join(t.get_text(' ',strip=True).split())
            if not text:continue
            parts.append(text)
            if t.name in ('h2','h3','h4'):headings.append(text)
        body='\n\n'.join(parts)
        if 40<len(body)<=1500000:
            ReadingSource.objects.filter(pk=item.pk,content='').update(content=body,license_url=license_url,headings=headings)
            item.refresh_from_db()
    except (OSError,ValueError,LookupError):pass


def text_of(item,row=None):
    body=(row.private_text if row and row.private_text else item.content)
    return item.summary+('\n\n'+body if body else '')


@never_cache
@require_POST
def room(request):
    f=request.POST
    op=f.get('action')
    if op=='search':return search(request)
    uid=f.get('id','')
    item=ReadingSource.objects.filter(pk=int(uid)).first() if re.fullmatch('[0-9]{1,18}',uid) else None
    if not item:return error('Reading unavailable.',404)
    user=request.user
    if op=='open':
        row=SavedReading.objects.filter(owner=user,source=item).first() if user.is_authenticated else None
        if not row or not row.private_text:
            if item.provider=='arXiv' and item.summary.startswith('Subjects:'):
                item=abstract_record(item.url.split('/abs/')[-1]) or item
            extract(item)
        return JsonResponse(dict(**{k:getattr(item,k) for k in FIELDS},headings=item.headings,private=bool(row and row.private_text),text=text_of(item,row),license=item.license_url,saved=bool(row),marks=list(row.marks.values()) if row else []))
    if not user.is_authenticated:return error('Sign in to save readings.',403)
    with transaction.atomic():
        if op in ('save','mark','import'):
            if op=='import':
                private=f.get('text','').strip()
                if not 20<=len(private)<=500000 or chr(0) in private:return error('Use a text PDF containing 20 to 500,000 characters.')
                if item.content:return error('Full text is already available.')
            if op=='mark':
                try:a,b=int(f['start']),int(f['end'])
                except (ValueError,KeyError):return error('Select a passage.')
                text=text_of(item,SavedReading.objects.filter(owner=user,source=item).first())
                if not 0<=a<b<=len(text) or b-a>3000 or text[a:b]!=f.get('quote') or not text[a:b].strip():return error('Select up to 3,000 characters in the reader.')
            row,new=SavedReading.objects.get_or_create(owner=user,source=item)
            if new:notify(user,'other','Reading saved','A reading was added to your private library.','articles/saved')
        row=SavedReading.objects.select_for_update().filter(owner=user,source=item).first()
        if not row:return error('Saved reading not found.',404)
        if op=='import':
            if row.private_text:return error('A private copy already exists.')
            row.private_text=private
            row.save(update_fields=['private_text'])
            return JsonResponse({'ok':True})
        if op=='remove':
            row.delete()
            return JsonResponse({'ok':True})
        if op in ('edit','delete'):
            pk=f.get('mark','')
            mark=row.marks.filter(pk=int(pk)).first() if re.fullmatch('[0-9]{1,18}',pk) else None
            if not mark:return error('Highlight not found.',404)
            if op=='delete':mark.delete()
        if op in ('edit','mark'):
            if op=='mark':
                if row.marks.filter(start__lt=b,end__gt=a).exists():return error('Choose a passage outside the existing highlights.')
                mark=ReadingMark(reading=row,start=a,end=b,quote=text[a:b])
            mark.note=f.get('note','').strip()[:4000]
            mark.color=f.get('color') if f.get('color') in COLORS else 'gold'
            mark.save()
        elif op not in ('delete','save'):return error('Unknown reading action.')
        return JsonResponse(dict(saved=True,marks=list(row.marks.values())))
