"""Portable OCW readers: never include executable HTML from a package."""
import json,re,html
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlsplit,unquote
from zipfile import ZipFile
from django.conf import settings
from django.http import JsonResponse,Http404
from .courses import CAT


class Cleaner(HTMLParser):
    allowed=set('p pre ul ol li table tr td th thead tbody h2 h3 h4 h5 strong b em i blockquote code sub sup br hr'.split())

    def __init__(self,origin,resources):
        super().__init__()
        self.origin=origin
        self.resources=resources
        self.skip=0
        self.out=[]

    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','noscript'):
            self.skip+=1
        if self.skip:
            return
        if tag in self.allowed:
            self.out.append('<'+tag+'>')
        if tag in ('a','img'):
            attrs=dict(attrs)
            raw=attrs.get('href' if tag=='a' else 'src') or ''
            if not raw:
                return
            try:
                url=urljoin(self.origin,raw).replace('/index.html','/')
                path=urlsplit(url)
            except ValueError:
                return
            if path.scheme not in ('http','https') or not path.netloc:
                return
            if path.hostname=='ocw.mit.edu':
                url='https://ocw.mit.edu'+path.path
            key=self.resources.get(path.path)
            extra=' data-page="'+key+'"' if key else ''
            self.out.append('<a target="_blank" rel="noopener noreferrer"'+extra+' href="'+html.escape(url,quote=True)+'">')
            if tag=='img':
                self.out.append(html.escape(attrs.get('alt') or 'View figure')+'</a>')

    def handle_endtag(self,tag):
        if tag in ('script','style','noscript'):
            self.skip=max(0,self.skip-1)
        if not self.skip and (tag in self.allowed or tag=='a'):
            self.out.append('</'+tag+'>')

    def handle_data(self,data):
        if not self.skip:
            self.out.append(html.escape(data))


def build(key,archive,root):
    c=CAT[key]
    with ZipFile(archive) as z:
        info=json.loads(z.read('data.json'))
        if (info.get('site_url_path') or '').rstrip('/').split('/')[-1] not in ('',c['url'].rstrip('/').split('/')[-1]):
            raise ValueError('Course edition mismatch')
        members=set(z.namelist())
        paths={n[:-9]:json.loads(z.read(n)) for n in sorted(members)
               if n.endswith('/data.json') and n.startswith(('pages/','resources/','video_galleries/')) and z.getinfo(n).file_size<5000000}
        mapping={urlsplit(c['url']+path).path:sha256(path.encode()).hexdigest()[:20] for path in paths}
        pages={}
        for path,record in paths.items():
            if record.get('draft'):
                continue
            url=c['url']+path
            ident=mapping[urlsplit(url).path]
            video=(record.get('video_metadata') or {}).get('youtube_id','')
            filename=unquote((record.get('file') or '').split('/')[-1])
            member='static_resources/'+filename
            digest=''
            if member in members and filename and z.getinfo(member).file_size<=100000000:
                digest=sha256(z.read(member)).hexdigest()
            if record.get('resourcetype')=='Image':
                continue
            parser=Cleaner(url,mapping)
            parser.feed(record.get('content') or record.get('description') or '')
            body=''.join(parser.out)
            pages[ident]=dict(path=path,title=record.get('title') or path,html=body,
                type='Video' if video else 'File' if filename else 'Lesson',
                file=filename,local=digest,video=video if re.fullmatch(r'[A-Za-z0-9_-]{11}',video or '') else '',
                category=', '.join(record.get('learning_resource_types') or []))
        payload=dict(pages=pages,title=info.get('course_title'),intro=info.get('course_description',''),
                     authors=', '.join(x.get('title','') for x in info.get('instructors',[])))
        root.mkdir(exist_ok=True,parents=True)
        temp=root/(key+'.tmp')
        temp.write_text(json.dumps(payload,ensure_ascii=False))
        temp.replace(root/(key+'.json'))
        return len(pages)


def reader(request,key):
    if key not in CAT:
        raise Http404
    folder=settings.COURSE_ROOT/key
    source=settings.BASE/'readers'/(key+'.json')
    if not source.exists() and (folder/'reader.json').exists():
        source=folder/'reader.json'
    if not source.exists():
        return JsonResponse({'pages':{}})
    data=json.loads(source.read_text())
    files=json.loads((folder/'index.json').read_text()) if (folder/'index.json').exists() else {}
    for page in data['pages'].values():
        if page['local'] not in files:
            page['local']=''
    return JsonResponse(data)

def extracted(request,digest,page=None):
    from django.http import FileResponse
    if not re.fullmatch('[0-9a-f]{64}',digest):raise Http404
    path=(settings.BASE/'readings30'/digest) if page is None else (settings.BASE/'scans30'/f'{digest}-{page}.jpg')
    if not path.is_file():raise Http404
    response=FileResponse(path.open('rb'),content_type='application/json' if page is None else 'image/jpeg')
    response['Cache-Control']='public, max-age=86400'
    return response
