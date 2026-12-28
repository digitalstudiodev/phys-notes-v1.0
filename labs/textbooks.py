"""LibreTexts bookshelf discovery and attributed section import."""
import hashlib
import json
import re
from datetime import date
from functools import lru_cache
from urllib.parse import urljoin, urlsplit, quote, unquote, urldefrag
from urllib.request import Request, build_opener, HTTPRedirectHandler, HTTPSHandler
from bs4 import BeautifulSoup, Comment
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods
from django.views.decorators.cache import never_cache
from .network import tls_context
from .models import TextbookPage, TextbookProgress

SUBJECTS = {'math':'Mathematics','phys':'Physics','chem':'Chemistry'}
HOSTS = {s+'.libretexts.org' for s in SUBJECTS}
LISTS = '.mt-subpage-listings-container a[href],.mt-guide-content a[href],.mt-listing-detailed a[href],.mt-content-container dl a[href]'
TAGS = set('div section p h2 h3 h4 h5 h6 blockquote figure figcaption img a span strong b i em small sup sub u br hr ol ul li table thead tbody tfoot tr th td caption pre code dl dt dd details summary'.split())


def key(url):
    return hashlib.sha256(unquote(url).rstrip('/').encode()).hexdigest()[:24]


def valid(url):
    u = urlsplit(url)
    return u.scheme == 'https' and u.netloc in HOSTS and (u.path=='/Bookshelves' or unquote(u.path).startswith('/Bookshelves/')) and not u.query and '..' not in unquote(u.path).split('/')


def children(doc, url):
    items = {}
    for a in doc.select(LISTS):
        dest = urldefrag(urljoin(url, a['href']))[0].rstrip('/')
        if not valid(dest) or not unquote(dest).startswith(unquote(url).rstrip('/')+'/'):
            continue
        name = unquote(dest.split('/')[-1]).replace('_',' ').removeprefix('Book: ')
        title = (a.get('title') or name).strip()
        if title.startswith(('http','Go to')) or not title or len(title)>120 or ': ' in title and len(title)>len(name)+10:
            title = name
        items[key(dest)] = {'url':dest, 'title':title}
    if not items:
        for script in doc.select('script[type="application/ld+json"]'):
            try:
                obj=json.loads(script.string or '{}')
            except ValueError:
                continue
            if not isinstance(obj,dict) or not isinstance(obj.get('relatedLink'),list):
                continue
            for dest in sorted(t for t in obj['relatedLink'] if isinstance(t,str)):
                if valid(dest) and unquote(dest).startswith(unquote(url).rstrip('/')+'/'):
                    items[key(dest)]={'url':dest,'title':unquote(dest.split('/')[-1]).replace('_',' ')}
        holder=doc.select_one('#subpagesHolder')
        if holder:
            try:
                parts=json.loads(holder.get_text())
            except ValueError:
                parts={}
            if isinstance(parts,dict):
                for slug in parts:
                    if not slug or '/' in slug or not re.match(r'^\d+',slug):
                        continue
                    dest=url.rstrip('/')+'/'+quote(slug,safe="()_-.,")
                    if valid(dest):
                        items.setdefault(key(dest),dict(url=dest,title=slug.replace('_',' ')))
        items=dict(sorted(items.items(),key=lambda p:p[1]['url']))
    # Some shelves also list every descendant. Keep the immediate level.
    return {k:v for k,v in items.items() if not any(key(v['url'].rsplit('/',i)[0]) in items for i in range(1,v['url'].count('/')-2))}


def clean(root, url):
    for bad in root.select('script,style,iframe,form,button,object,svg,template,noscript,.mt-subpage-listings-container,.mt-guide-content,.mt-listing-detailed,.mt-toc'):
        bad.decompose()
    for node in root.find_all(string=lambda t:isinstance(t,Comment)):
        node.extract()
    for t in list(root.find_all(True)):
        if t.name not in TAGS:
            t.unwrap()
            continue
        old,t.attrs = t.attrs,{}
        if t.name in ('th','td'):
            for attr in ('colspan','rowspan'):
                if str(old.get(attr,'')).isdigit():
                    t[attr]=old[attr]
        if t.name=='img':
            src=urljoin(url,old.get('src',''))
            alt=old.get('alt','Diagram in original')
            if urlsplit(src).netloc not in HOSTS or not src.startswith('https://'):
                t.replace_with(alt)
            else:
                t.attrs=dict(src=src,alt=alt,loading='lazy',referrerpolicy='no-referrer')
        if t.name=='a':
            dest=urljoin(url,old.get('href',''))
            if dest.startswith('https://'):
                t.attrs=dict(href=dest,target='_blank',rel='noopener noreferrer')
    return root.decode_contents()


def parse(doc, url):
    main=doc.select_one('.mt-content-container')
    title=doc.select_one('h1')
    if not main or not title:
        raise ValueError('Missing article')
    page=dict(title=title.get_text(' ',strip=True),url=url,children=children(doc,url),checked=date.today().isoformat())
    credit=main.select_one('.autoattribution')
    license_link=credit.select_one('a[href*="creativecommons.org/"]') if credit else None
    if not license_link:
        return page
    license_url=license_link['href']
    if not re.fullmatch(r'https://creativecommons.org/(licenses/by(-nc)?(-sa)?|publicdomain/zero)/[1-4]\.0/?',license_url):
        return page
    page.update(license=license_url,rights=license_link.get_text(' ',strip=True),credit=clean(credit,url))
    credit.decompose()
    if main.get_text(strip=True) or main.find('img'):
        page['html']=clean(main,url)
    return page


class RestrictedRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not valid(newurl):
            raise ValueError()
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def fetch(url):
    if not valid(url):
        raise ValueError()
    opener=build_opener(RestrictedRedirect(),HTTPSHandler(context=tls_context()))
    with opener.open(Request(url,headers={'User-Agent':'PhysNotesReader/1.0 (+https://www.phys-notes.com)'}),timeout=12) as r:
        raw=r.read(4000001)
        if len(raw)>4000000:
            raise ValueError()
        return BeautifulSoup(raw.decode('utf8'),'html.parser')


@lru_cache(maxsize=1)
def catalog():
    return json.loads((settings.BASE/'textbooks39.json').read_text())


def locate(k):
    return catalog()['items'].get(k) or TextbookPage.objects.filter(pk=k).values_list('page',flat=True).first()


def sync(k,node):
    page=parse(fetch(node['url']),node['url'])
    page['parent']=node.get('parent','')
    for i,child in page['children'].items():
        if i not in catalog()['items']:
            TextbookPage.objects.get_or_create(pk=i,defaults={'page':dict(child,parent=k)})
    TextbookPage.objects.update_or_create(pk=k,defaults={'page':page})
    return page


def visible(item):
    if not settings.TEXTBOOK_ALLOW_NC and '/by-nc' in item.get('license',''):
        return {k:v for k,v in item.items() if k!='html'}
    return item


@require_GET
def library(request,k=''):
    if not k:
        data=catalog()
        # Include searchable metadata for imported pages, without shipping
        # every cached chapter body on each visit.
        items={k:visible(v) for k,v in data['items'].items()}
        for k,obj in TextbookPage.objects.values_list('pk','page').iterator():
            items[k]={a:obj[a] for a in ('title','url','parent') if a in obj}
            if 'checked' in obj:
                items[k]['updated']=True
                items[k]['children']=list(obj.get('children',{}))
        return JsonResponse(dict(data,items=items))
    item=TextbookPage.objects.filter(pk=k).values_list('page',flat=True).first() or locate(k)
    if not item:
        return JsonResponse({},status=404)
    if 'checked' not in item:
        try:
            item=sync(k,item)
        except (OSError,ValueError,TimeoutError):
            return JsonResponse({'url':item['url']},status=503)
    return JsonResponse(visible(item))


@never_cache
@require_http_methods(['GET','POST'])
def progress(request):
    if not request.user.is_authenticated:
        return JsonResponse({},status=403)
    rows=TextbookProgress.objects.filter(owner=request.user)
    if request.method=='GET':
        return JsonResponse(dict(rows.values_list('page','state')))
    k=request.POST.get('page','')
    raw=request.POST.get('state','')
    try:
        if not re.fullmatch('[a-f0-9]{24}',k) or not locate(k) or len(raw)>48000:
            raise ValueError()
        state=json.loads(raw)
        if not isinstance(state,dict) or not isinstance(state.get('marks',[]),list):
            raise ValueError()
        for m in state.get('marks',[]):
            if not isinstance(m,dict) or not isinstance(m.get('quote'),str) or not isinstance(m.get('note'),str):
                raise ValueError()
    except ValueError:
        return JsonResponse({},status=400)
    TextbookProgress.objects.update_or_create(owner=request.user,page=k,defaults={'state':state})
    return JsonResponse({'ok':True})
