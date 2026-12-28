"""Daily samples from the same filtered JSearch adapter as the board."""
import hashlib
import logging
import os
import time
from collections import Counter
from datetime import timedelta
from django.conf import settings
from django.db import close_old_connections
from django.http import JsonResponse
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from .feeds import jobs, failure_code
from .models import MarketSnapshot

AREAS = {
    'quantum':('Quantum information','quantum computing scientist'),
    'optics':('Optics and photonics','optical engineer photonics'),
    'materials':('Materials and semiconductors','semiconductor process engineer'),
    'nuclear':('Nuclear and plasma physics','nuclear OR plasma physicist'),
    'astro':('Astronomy and astrophysics','astrophysicist OR astronomer'),
    'medical':('Medical physics','medical physicist'),
    'research':('Research and academia','physics research scientist OR physics postdoc'),
    'teaching':('Education','physics teacher'),
    'data':('Data science and AI','data scientist machine learning'),
    'software':('Software and scientific computing','scientific software engineer'),
    'finance':('Quantitative finance','quantitative researcher finance'),
    'engineering':('Systems and instrumentation','instrumentation engineer'),
}
SOURCE='jsearch45'
def config():
    provider=os.getenv('JSEARCH_PROVIDER','openwebninja' if os.getenv('OPENWEBNINJA_API_KEY') and not os.getenv('JSEARCH_API_KEY') else 'rapidapi').strip().lower()
    alias='OPENWEBNINJA_API_KEY' if provider=='openwebninja' else 'RAPIDAPI_KEY'
    return provider,(os.getenv('JSEARCH_API_KEY') or os.getenv(alias) or '').strip()


def refresh(force=False):
    provider,key=config()
    if not key:return 'unconfigured'
    ts=now()
    lease,created=MarketSnapshot.objects.get_or_create(source=SOURCE+'-run',day=ts.date(),defaults=dict(captured=ts,payload={}))
    if not created and not force:
        if lease.payload.get('done') or not MarketSnapshot.objects.filter(pk=lease.pk,captured__lt=ts-timedelta(hours=3)).update(captured=ts):return 'already scheduled'
    found={}; failed={}; partial={}
    for slug,(_,term) in AREAS.items():
        try:
            rows=jobs(key,provider,dict(query=term+' in United States',date_posted='month',page=1,num_pages=1))
        except Exception as exc:
            failed[slug]=failure_code(exc)
            if failed[slug] in ('quota','unauthorized','subscription'):
                failed.update({k:failed[slug] for k in list(AREAS)[list(AREAS).index(slug):]})
                break
            continue
        if getattr(rows,'failures',None):partial[slug]=rows.failures
        for job in rows:
            uid=hashlib.sha256(job['url'].encode()).hexdigest()[:20]
            entry=found.setdefault(uid,dict(job,id=uid,areas=[]))
            if slug not in entry['areas']:entry['areas'].append(slug)
    if found:
        MarketSnapshot.objects.update_or_create(source=SOURCE,day=ts.date(),defaults=dict(captured=now(),payload=dict(items=list(found.values()),failed=failed,partial=partial)))
    lease.payload=dict(done=bool(found),failed=failed,empty=not found)
    lease.save(update_fields=['payload'])
    MarketSnapshot.objects.filter(source__in=[SOURCE,SOURCE+'-run'],day__lt=ts.date()-timedelta(days=90)).delete()
    return f'{len(found)} postings, {len(failed)} searches unavailable'


def loop():
    while True:
        close_old_connections()
        try:refresh()
        except Exception:logging.getLogger(__name__).exception('Market refresh failed')
        finally:close_old_connections()
        time.sleep(1800)


@never_cache
def trends(request):
    snapshots=MarketSnapshot.objects.filter(source=SOURCE)
    latest=snapshots.first()
    run=MarketSnapshot.objects.filter(source=SOURCE+'-run').first()
    warning=''
    if run and run.payload.get('empty'):
        warning='No verified posting links in the latest refresh. '+', '.join(sorted(set(run.payload.get('failed',{}).values())))
    if not latest:return JsonResponse(dict(status='waiting' if config()[1] else 'unconfigured',items=[],warning=warning))
    rows=latest.payload['items']
    prior=snapshots.filter(day__lt=latest.day).first()
    def counts(items):return Counter(k for x in items for k in x['areas'])
    current=counts(rows)
    old=counts(prior.payload['items']) if prior else {}
    areas=[dict(key=k,name=name,query=q,partial=latest.payload.get('partial',{}).get(k,{}),count=None if k in latest.payload['failed'] else current[k],
                before=old[k] if prior and k not in prior.payload['failed'] else None) for k,(name,q) in AREAS.items()]
    series=[dict(day=x.day,count=len(x.payload['items']),partial=bool(x.payload['failed'] or x.payload.get('partial'))) for x in snapshots[:30]]
    return JsonResponse(dict(status='ok',warning=warning,series=series[::-1],asof=latest.captured,stale=latest.day<now().date(),before=prior.day if prior else None,
        areas=areas,items=rows,titles=Counter(j['title'].strip() for j in rows).most_common(10)))
