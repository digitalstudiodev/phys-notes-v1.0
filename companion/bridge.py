"""Single-user Phys Notes storage companion. Run on the learner's machine."""
import argparse
import base64
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.parse import urlparse,quote
from urllib.error import HTTPError

PORT=48738
LIMIT=256*1024**2
LOCK=threading.Lock()
CLOUD={'Google Drive','Microsoft OneDrive','Dropbox','Amazon S3','Azure Blob Storage','Self-hosted','University storage'}
COMPUTE={'Jupyter','Google Colab','University HPC'}
KINDS=CLOUD|COMPUTE|{'Local folder','PostgreSQL','Supabase','GitHub'}
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):return None

def fetch(url,method='GET',data=None,token='',github=False):
    u=urlparse(url)
    if u.scheme!='https' and not (u.scheme=='http' and u.hostname in ('localhost','127.0.0.1')):raise ValueError
    headers={'User-Agent':'PhysNotesCompanion/38','Content-Type':'application/json'}
    if token:headers['Authorization']=('Bearer ' if github else 'token ')+token
    r=Request(url,data=None if data is None else json.dumps(data).encode(),headers=headers,method=method)
    with build_opener(NoRedirect()).open(r,timeout=40) as f:return json.load(f)


def remote(config,op,file,data=None):
    base=config['remote'].rstrip('/')
    if not re.fullmatch(r'[\w .-]+:[^\r\n]*',base) or base.startswith('-'):raise ValueError
    path=base+('' if base.endswith(':') else '/')+file
    def execute(*args,body=None):
        return subprocess.run(['rclone',*args,'--retries','1','--low-level-retries','1'],input=body,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
    if op=='put':
        result=execute('rcat',path,body=data)
    elif op=='del':result=execute('deletefile',path)
    elif op=='get':
        result=execute('cat',path)
        if result.returncode in (3,4):return None
    else:result=execute('lsjson',path,'--stat')
    if result.returncode:raise OSError
    return result.stdout


def store(c,op,key,data=None):
    kind=c['type']
    if kind=='Local folder':
        p=Path(c['path']).expanduser() / 'PhysNotes' / key
        if op=='get':return p.read_bytes() if p.is_file() else None
        if op=='del':p.unlink(missing_ok=True);return
        p.parent.mkdir(exist_ok=True,parents=True)
        with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:f.write(data)
        os.replace(f.name,p)
    elif kind in CLOUD:
        return remote(c,op,'PhysNotes/'+key,data)
    elif kind in ('PostgreSQL','Supabase'):
        import psycopg
        with psycopg.connect(os.environ[c['dsn_env']],connect_timeout=10) as db:
            db.execute('CREATE TABLE IF NOT EXISTS phys_notes_objects (path text PRIMARY KEY, body bytea NOT NULL)')
            if op=='put':db.execute('INSERT INTO phys_notes_objects(path,body) VALUES(%s,%s) ON CONFLICT(path) DO UPDATE SET body=excluded.body',(key,data))
            if op=='del':db.execute('DELETE FROM phys_notes_objects WHERE path=%s',(key,))
            if op=='get':
                row=db.execute('SELECT body FROM phys_notes_objects WHERE path=%s',(key,)).fetchone()
                return bytes(row[0]) if row else None
    else:raise ValueError


def send_notebook(c,data):
    book=json.loads(data)
    if book.get('nbformat')!=4 or not isinstance(book.get('cells'),list):raise ValueError
    name='Phys-Notes-'+secrets.token_hex(7)+'.ipynb'
    kind=c['type']
    if kind=='Google Colab':
        remote(c,'put',name,data)
        fid=json.loads(remote(c,'stat',name))['ID']
        return 'https://colab.research.google.com/drive/'+quote(fid,safe='')
    if kind=='University HPC' and c.get('remote'):
        remote(c,'put',name,data)
        return c.get('portal','')
    token=os.environ[c['token_env']]
    if kind=='GitHub':
        repo=c['repo']
        if not re.fullmatch(r'[\w.-]+/[\w.-]+',repo):raise ValueError
        url='https://api.github.com/repos/'+repo
        if not fetch(url,token=token,github=True)['private']:raise ValueError
        response=fetch(url+'/contents/PhysNotes/'+name,'PUT',{'message':'Save Phys Notes workbook','content':base64.b64encode(data).decode()},token,True)
        return response['content']['html_url']
    if kind not in ('University HPC','Jupyter'):raise ValueError
    base=c['url'].rstrip('/')
    fetch(base+'/api/contents/'+name,'PUT',dict(type='notebook',format='json',content=book),token)
    return base+'/lab/tree/'+name


def check(c):
    kind=c['type']
    if kind in CLOUD or kind in ('Google Colab','University HPC') and c.get('remote'):
        if not shutil.which('rclone'):raise OSError
        remote(c,'stat','')
    elif kind in ('PostgreSQL','Supabase','Local folder'):
        test='test-'+secrets.token_hex(12)
        store(c,'put',test,b'connection test')
        if store(c,'get',test)!=b'connection test':raise ValueError
        store(c,'del',test)
    elif kind=='GitHub':
        if not fetch('https://api.github.com/repos/'+c['repo'],token=os.environ[c['token_env']],github=True)['private']:raise ValueError
    else:fetch(c['url'].rstrip('/')+'/api/status',token=os.environ[c['token_env']])


def dispatch(config,parts,data):
    if parts==['connections']:
        return dict(connections=[dict(id=k,type=c['type'],label=c.get('label',k),use='compute' if c['type'] in COMPUTE else 'workbook' if c['type']=='GitHub' else 'storage') for k,c in config.items()])
    op,target,*rest=parts
    c=config[target]
    if op=='test':
        check(c);return dict(ok=True)
    if op=='notebook':
        if len(data)>10*1024**2:raise ValueError
        return dict(url=send_notebook(c,data))
    space,key=rest
    if not re.fullmatch('[a-f0-9]{32}',space) or not re.fullmatch(r'(?:index\.json|[a-f0-9]{32}\.[a-z0-9]{1,10})',key):raise ValueError
    path=space+'/'+key
    if op=='read':
        result=store(c,'get',path)
        if result is None and key=='index.json':return b'{}'
        if result is None:raise FileNotFoundError
        return result
    if op=='write':
        if key=='index.json':
            old=store(c,'get',path)
            if json.loads(data)['version']!=json.loads(old or b'{}').get('version',0)+1:raise RuntimeError
        store(c,'put',path,data)
        return dict(ok=True)
    if op=='delete' and key!='index.json':
        store(c,'del',path)
        return dict(ok=True)
    raise ValueError


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def valid(self):
        return self.headers.get('Host')=='127.0.0.1:'+str(PORT) and self.headers.get('Origin')==self.server.origin
    def respond(self,code,result):
        blob=isinstance(result,bytes)
        body=result if blob else json.dumps(result).encode()
        self.send_response(code)
        if self.valid():
            self.send_header('Access-Control-Allow-Origin',self.server.origin)
            self.send_header('Access-Control-Allow-Private-Network','true')
            self.send_header('Access-Control-Allow-Headers','Authorization,Content-Type')
            self.send_header('Access-Control-Allow-Methods','POST,OPTIONS')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type','application/octet-stream' if blob else 'application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_OPTIONS(self):self.respond(200 if self.valid() else 403,{})
    def do_POST(self):
        if not self.valid() or not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+self.server.token).encode()):
            return self.respond(403,dict(error='Pair again with the code shown by the companion.'))
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<=n<=LIMIT:raise ValueError
            payload=self.rfile.read(n)
            if len(payload)!=n:raise ValueError
            with LOCK:result=dispatch(self.server.targets,self.path.strip('/').split('/'),payload)
        except RuntimeError:return self.respond(409,dict(error='Storage changed elsewhere. Refresh before trying again.'))
        except Exception as exc:
            print('Connection failed:',type(exc).__name__,getattr(exc,'code',''),flush=True)
            return self.respond(502,dict(error='Check the provider configuration, permissions and connection in your companion.'))
        self.respond(200,result)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',default=str(Path.home()/'.phys-notes.json'))
    args=parser.parse_args()
    cfg=json.loads(Path(args.config).expanduser().read_text())
    origin=cfg['origin'].rstrip('/')
    if not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::\d+)?|http://(?:localhost|127\.0\.0\.1):\d+',origin):raise SystemExit('Set an exact Phys Notes origin.')
    for k,c in cfg['targets'].items():
        if not re.fullmatch('[A-Za-z0-9_-]{1,40}',k) or c['type'] not in KINDS:raise SystemExit('Invalid target: '+k)
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    server.token=secrets.token_urlsafe(32)
    server.origin=origin
    server.targets=cfg['targets']
    print('Phys Notes companion for',origin,'\nPairing code:',server.token,'\nKeep this terminal open. Stop with Ctrl+C.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:server.server_close()


if __name__=='__main__':main()
