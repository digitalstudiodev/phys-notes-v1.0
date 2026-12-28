"""Archive OCW packages outside the public web root. Never execute downloaded code."""
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from html.parser import HTMLParser
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urljoin, urlsplit
from urllib.request import Request,urlopen
from zipfile import ZipFile,BadZipFile
from labs.courses import CAT
from labs.network import tls_context
from time import sleep
import json, os, re


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls=[]

    def handle_starttag(self,tag,attrs):
        link=dict(attrs).get('href') or ''
        if tag=='a' and urlsplit(link).path.lower().endswith('.zip'):
            self.urls.append(link)


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.body=[]
        self.depth=0
        self.skip=0

    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','nav','footer','noscript'):
            self.skip+=1
        if tag in ('main','article'):
            self.depth+=1

    def handle_endtag(self,tag):
        if tag in ('main','article'):
            self.depth=max(0,self.depth-1)
        if tag in ('script','style','nav','footer','noscript'):
            self.skip=max(0,self.skip-1)

    def handle_data(self,data):
        if self.depth and not self.skip and data.strip():
            self.body.append(data.strip())


def request(url):
    return urlopen(Request(url,headers={'User-Agent':'PhysNotes/26 course archive'}),timeout=25,context=tls_context())


def download(course,folder):
    base=course['url']+'download/'
    page=Links()
    with request(base) as r:
        page.feed(r.read(12000000).decode('utf-8','replace'))
    urls=[urljoin(base,x) for x in page.urls]
    target=next((u for u in urls if u.startswith(course['url']) and '/' not in urlsplit(u).path.rstrip('/').split('/')[-1] and '/resources/' not in u and re.search(r'\d.*(?:fall|spring|summer|iap|january).*\.zip',u,re.I)),None)
    if not target:
        raise ValueError('Package not detected. Use --archive with the official download.')
    with NamedTemporaryFile(dir=folder,delete=False) as out:
        path=Path(out.name)
        try:
            with request(target) as response:
                while chunk:=response.read(1024*1024):
                    if out.tell()+len(chunk)>2_000_000_000:
                        raise ValueError('Package exceeds 2 GB')
                    out.write(chunk)
        except Exception:
            path.unlink(missing_ok=True)
            raise
    return path


def ingest(path,folder):
    from hashlib import sha256
    manifest={}
    with ZipFile(path) as package:
        files=package.infolist()
        if len(files)>40000 or sum(x.file_size for x in files)>5_000_000_000:
            raise ValueError('Oversized archive')
        for member in files:
            name=member.filename
            if member.is_dir() or member.file_size>100000000 or '..' in Path(name).parts:
                continue
            ext=Path(name).suffix.lower()
            if ext not in ('.pdf','.docx','.txt','.py','.ipynb','.csv','.pptx','.html','.m','.xlsx','.zip','.mp3','.mp4'):
                continue
            if ext=='.html' and '/pages/' not in '/'+name:
                continue
            data=package.read(member)
            if ext=='.html':
                article=Article()
                article.feed(data.decode('utf8','replace'))
                data='\n\n'.join(article.body).encode()
                if not data:
                    continue
                name=name.removesuffix('/index.html')+'.txt'
            if ext=='.pdf' and not data.startswith(b'%PDF-'):
                continue
            key=sha256(data).hexdigest()
            (folder/key).write_bytes(data)
            manifest[key]=name
    if not manifest:
        raise ValueError('No supported files')
    temp=folder/'index.tmp'
    temp.write_text(json.dumps(manifest))
    temp.replace(folder/'index.json')
    return len(manifest)


class Command(BaseCommand):
    help='Operator only. Fetch OCW course packages and index supported student resources.'
    def add_arguments(self,p):
        p.add_argument('course',choices=['all','launch',*CAT])
        p.add_argument('--archive',type=Path)
        p.add_argument('--refresh',action='store_true')
    def handle(self,course,archive,refresh,**kwargs):
        if archive and course not in CAT:
            raise CommandError('Choose one course for a local package.')
        errors=0
        for key,c in CAT.items():
            if course not in ('all',key) and not (course=='launch' and c['phase']==1):
                continue
            if not archive and key in ('6-036','8-371x'):
                self.stdout.write(key+' uses MIT Open Learning Library. Source links only.')
                continue
            folder=settings.COURSE_ROOT/key
            folder.mkdir(parents=True,exist_ok=True)
            if not refresh and (folder/'index.json').exists():
                continue
            path=None
            try:
                path=archive or download(c,folder)
                count=ingest(path,folder)
                if not archive:
                    os.replace(path,folder/'source.zip')
                self.stdout.write(f'{key}: {count} indexed')
            except (ValueError,OSError,BadZipFile,RuntimeError) as exc:
                errors+=1
                self.stderr.write(f'{key}: {exc}')
            finally:
                if path and not archive:
                    path.unlink(missing_ok=True)
            if not archive and course in ('all','launch'):
                sleep(1)
        if errors:
            raise CommandError(f'{errors} imports incomplete')
