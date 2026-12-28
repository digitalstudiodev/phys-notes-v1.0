import socket, ssl, gzip
from http.client import HTTPException
from .network import tls_context
"""Public feeds with fixed upstream queries and last successful results."""
import datetime
from urllib.error import HTTPError
from hashlib import sha256
import json
import os
import re
from html import unescape
from urllib.parse import urlencode, urlsplit, parse_qs
from urllib.request import Request, urlopen

from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_GET


class FeedFailure(Exception):
    pass


def read(url,headers=None):
    request=Request(url,headers={**(headers or {}),'User-Agent':'PhysNotes/24','Accept':'application/json','Accept-Encoding':'gzip, identity'})
    with urlopen(request,timeout=10,context=tls_context()) as response:
        stream=gzip.GzipFile(fileobj=response) if response.headers.get('Content-Encoding','').lower()=='gzip' else response
        raw=stream.read(12000001)
        if len(raw)>12000000:
            raise FeedFailure('oversized')
        if not raw.strip():
            raise FeedFailure('empty_response')
        return json.loads(raw)


def job_rows(payload):
    if isinstance(payload,list):
        return payload
    if not isinstance(payload,dict):
        raise FeedFailure('format')
    if str(payload.get('status','OK')).lower() not in ('ok','success','200','true') or payload.get('error'):
        message=str(payload.get('message') or payload.get('error')).lower()
        if 'quota' in message or 'rate limit' in message:
            raise FeedFailure('quota')
        if 'key' in message or 'unauthorized' in message:
            raise FeedFailure('unauthorized')
        if 'subscri' in message:
            raise FeedFailure('subscription')
        raise FeedFailure('rejected')
    rows=payload.get('data',payload)
    if isinstance(rows,dict):
        rows=rows.get('jobs',rows.get('results'))
    if not isinstance(rows,list):
        raise FeedFailure('format')
    return rows


def failure_code(exc):
    if isinstance(exc,FeedFailure):
        return str(exc)
    if isinstance(exc,HTTPError):
        return {400:'bad_request',401:'unauthorized',403:'subscription',404:'endpoint',429:'quota'}.get(exc.code,'provider_error')
    reason=getattr(exc,'reason',exc)
    if isinstance(reason,ssl.SSLCertVerificationError):
        return 'certificate'
    if isinstance(reason,ssl.SSLError):
        return 'tls'
    if isinstance(reason,socket.gaierror):
        return 'dns'
    if isinstance(reason,TimeoutError):
        return 'timeout'
    if isinstance(reason,(json.JSONDecodeError,UnicodeDecodeError,gzip.BadGzipFile,EOFError)):
        return 'invalid_json'
    if isinstance(reason,OSError):
        return 'connection'
    return 'format'


def posting(url):
    try:
        p = urlsplit(url)
        if p.scheme != 'https' or not re.fullmatch(r'(?:[a-z]+\.)?(linkedin|indeed)\.com', p.netloc):
            return
        if p.netloc.endswith('linkedin.com') and re.fullmatch(r'/jobs/view/(?:[^/]+-)?\d+/?',p.path):
            return 'LinkedIn', 'https://www.linkedin.com'+p.path.rstrip('/')
        params=parse_qs(p.query)
        key=(params.get('jk') or params.get('vjk') or [''])[0]
        if p.netloc.endswith('indeed.com') and p.path in ('/viewjob','/m/viewjob','/rc/clk','/jobs','/pagead/clk') and re.fullmatch('[a-zA-Z0-9_-]+',key):
            return 'Indeed','https://www.indeed.com/viewjob?jk='+key
    except ValueError:
        return


class Matches(list):
    def __init__(self, rows, failures):
        super().__init__(rows)
        self.failures=failures


def jobs(key,provider='rapidapi',filters=None):
    if not filters:
        return query_jobs(key,provider)
    from concurrent.futures import ThreadPoolExecutor
    filters=dict(filters)
    source=filters.pop('publisher','')
    publishers=[source] if source in ('Indeed','LinkedIn') else ['Indeed','LinkedIn']
    found={}
    failures={}
    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks={name:pool.submit(query_jobs,key,provider,dict(filters,query=filters['query']+' via '+name)) for name in publishers}
        for name,task in tasks.items():
            try:
                for row in task.result():
                    if not source or row['source']==source:found[row['url']]=row
            except (FeedFailure,OSError,ValueError,KeyError,TypeError,AttributeError,EOFError,HTTPException) as exc:
                failures[name]=failure_code(exc)
    if not found and failures:raise FeedFailure(next(iter(failures.values())))
    return Matches(found.values(),failures)


def query_jobs(key,provider,filters=None):
    filters=filters or {}
    if provider=='rapidapi':
        host='jsearch.p.rapidapi.com'
        endpoint='https://'+host+'/search?'
        headers={'X-RapidAPI-Key':key,'X-RapidAPI-Host':host}
    elif provider=='openwebninja':
        endpoint='https://api.openwebninja.com/jsearch/search-v2?'
        headers={'x-api-key':key}
    else:
        raise ValueError('Unknown provider')
    found={}
    for query in ([filters['query']] if filters else ('physicist OR "physics engineer" in United States','physics research scientist in United States')):
        params=urlencode(dict(dict(query=query,country='us',page=1,num_pages=1),**filters))
        data=read(endpoint+params,headers)
        rows=job_rows(data)
        for job in rows:
            if not isinstance(job,dict) or not job.get('job_title'):
                continue
            desc=str(job.get('job_description') or '').strip()
            options=job.get('apply_options') or job.get('job_apply_options') or []
            if not isinstance(options,list):
                options=[]
            urls=[job.get('job_apply_link'),job.get('job_link')]+[a.get('apply_link') or a.get('link') or a.get('url') for a in options if isinstance(a,dict)]
            for link in urls:
                match=posting(unescape(link.strip())) if isinstance(link,str) else None
                if match:
                    source,url=match
                    location=job.get('job_location') or ', '.join(str(x) for x in (job.get('job_city'),job.get('job_state')) if x)
                    found[url]=dict(title=job['job_title'],company=job.get('employer_name') or '',
                                    location=location or ('Remote' if job.get('job_is_remote') else ''),
                                    posted=job.get('job_posted_at_datetime_utc'),remote=job.get('job_is_remote'),employment=job.get('job_employment_type'),salary=job.get('job_max_salary'),period=job.get('job_salary_period'),currency=job.get('job_salary_currency'),description=desc[:25000] or 'See the original posting for details.',source=source,url=url)
        if found:
            break
    return list(found.values())


def research():
    data = read('https://inspirehep.net/api/jobs?size=30&sort=mostrecent')
    rows = []
    for hit in data['hits']['hits']:
        m = hit['metadata']
        deadline = m.get('deadline_date') or ''
        if deadline and deadline < datetime.date.today().isoformat():
            continue
        if not str(hit['id']).isdigit() or m.get('status') in ('closed','withdrawn'):
            continue
        title = m.get('position') or m.get('title')
        if not title:
            continue
        org = ', '.join(a.get('value','') for a in m.get('institutions') or [])
        rows.append(dict(title=title,company=org,deadline=deadline,url='https://inspirehep.net/jobs/'+str(hit['id'])))
    return rows[:15]


@require_GET
def listings(request, kind):
    provider=os.getenv('JSEARCH_PROVIDER','openwebninja' if os.getenv('OPENWEBNINJA_API_KEY') and not os.getenv('JSEARCH_API_KEY') else 'rapidapi').strip().lower()
    alias='OPENWEBNINJA_API_KEY' if provider=='openwebninja' else 'RAPIDAPI_KEY'
    key=(os.getenv('JSEARCH_API_KEY') or os.getenv(alias) or '').strip()
    if kind=='jobs' and provider not in ('rapidapi','openwebninja'):
        return JsonResponse(dict(items=[],status='provider'))
    if kind == 'jobs' and not key:
        return JsonResponse(dict(items=[],status='unconfigured'))
    filters={}
    if kind=='jobs' and request.GET.get('q'):
        g=request.GET
        filters=dict(query=g['q'][:100]+' in '+(g.get('where','')[:80] or 'United States'),page=min(20,int(g['page'])) if re.fullmatch('[1-9][0-9]?',g.get('page','')) else 1)
        if g.get('publisher') in ('Indeed','LinkedIn'):filters['publisher']=g['publisher']
        if g.get('date') in ('today','3days','week','month'):filters['date_posted']=g['date']
        if g.get('type') in ('FULLTIME','PARTTIME','CONTRACTOR','INTERN'):filters['employment_types']=g['type']
        if g.get('remote'):filters['remote_jobs_only']='true'
        if g.get('level') in ('under_3_years_experience','more_than_3_years_experience','no_experience'):filters['job_requirements']=g['level']
        bucket='jobquery44:'+str(request.user.pk or request.META.get('REMOTE_ADDR'))
        cache.add(bucket,0,300)
        if cache.incr(bucket)>30:return JsonResponse(dict(items=[],status='quota'))
    name = 'feed46-'+sha256(str(filters).encode()).hexdigest()[:20]+kind+sha256((provider+key).encode()).hexdigest()[:16]
    result = cache.get(name)
    if result is None:
        try:
            items = (jobs(key,provider,filters) if filters else jobs(key,provider)) if kind=='jobs' else research()
            result = dict(items=items,failures=getattr(items,'failures',{}),status='ok',asof=datetime.datetime.now(datetime.timezone.utc).isoformat())
            if items:
                cache.set(name+'-last',result,86400)
        except (FeedFailure,OSError,ValueError,KeyError,TypeError,AttributeError,EOFError,HTTPException) as exc:
            result=dict(cache.get(name+'-last',dict(items=[])),status=failure_code(exc))
            if isinstance(exc,HTTPError):
                result['http']=exc.code
        cache.set(name,result,1800 if result['status']=='ok' and result['items'] else 60)
    return JsonResponse(result)
