"""Public job boards, recent arXiv listing counts, and US occupational benchmarks."""
import json, re, time, html, logging, threading
from datetime import timedelta
from urllib.request import Request,urlopen
from urllib.parse import urlparse
from django.conf import settings
from django.core.cache import cache
from django.db import close_old_connections
from django.http import JsonResponse
from django.utils.timezone import now
from django.views.decorators.cache import never_cache
from .models import MarketSnapshot

SEED=json.loads((settings.BASE/'market.json').read_text())
BOARDS={r['slug']:r['company'] for r in SEED['jobs']}
BOARDS.update(ionq='IonQ')
KEYWORDS=re.compile(r'physic|qubit|quantum|photon|optical|optics|laser|plasma|fusion|semiconductor|accelerator|cryogen|atomic|materials scien|astrophys|spectroscop|nanofab|research scientist|computational scien|scientific comput|detector|superconduct|magnetics|nuclear|applied scientist|experimental scien|theoretical scien|research fellow|postdoc',re.I)
BLS='https://www.bls.gov/ooh/life-physical-and-social-science/physicists-and-astronomers.htm'
AIP='https://www.aip.org/statistics/physics-bachelors-initial-employment-academic-years-2023-24-and-2024-25'
REPORT=dict(salary=172250,year='May 2025',growth='7',start='2025',end='2035',openings=1500)
log=logging.getLogger(__name__)

def read(url):
    req=Request(url,headers={'User-Agent':'PhysNotes/7.0 (+%s)'%settings.SITE_URL})
    with urlopen(req,timeout=8) as r:
        data=r.read(6000001)
    if len(data)>6000000:raise ValueError('Feed too large')
    return data.decode('utf-8')

def clean(raw):
    return ' '.join(html.unescape(re.sub('<[^>]+>',' ',raw)).split())

def api_jobs(slug):
    data=json.loads(read('https://boards-api.greenhouse.io/v1/boards/'+slug+'/jobs'))
    rows={}
    for job in data['jobs']:
        title=job['title'].strip()
        url=job['absolute_url']
        if urlparse(url).scheme!='https' or not KEYWORDS.search(title):continue
        rows[job['id']]=dict(slug=slug,title=title,company=BOARDS[slug],location=(job.get('location') or {}).get('name') or 'See posting',
                            url=url,updated=job.get('updated_at',''))
    return list(rows.values())

def jobs(slug):
    try:return api_jobs(slug)
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        # Public listing links on the employer page are a second source.
        base='https://job-boards.greenhouse.io/'+slug
        page=read(base)
        rows={}
        found=False
        for href,body in re.findall(r'<a\b[^>]*?href="([^"]+)"[^>]*>(.*?)</a>',page,re.S|re.I):
            match=re.match(r'^(?:https://job-boards\.greenhouse\.io)?/'+re.escape(slug)+r'/jobs/(\d+)',href)
            if not match:continue
            fields=[clean(t) for t in re.findall(r'<p\b[^>]*>(.*?)</p>',body,re.S|re.I)]
            if not fields:continue
            found=True
            title=fields[0]
            if not KEYWORDS.search(title):continue
            rows[match[1]]=dict(slug=slug,title=title,company=BOARDS[slug],location=fields[1] if len(fields)>1 else 'See posting',
                                url=base+'/jobs/'+match[1],updated='')
        if not found:raise ValueError('No recognizable job links')
        return list(rows.values())

def research(area):
    page=clean(read(area['url']))
    total=re.search(r'Total of ([0-9,]+) entries',page,re.I)
    dates=list(dict.fromkeys(re.findall(r'\b\w{3}, \d{1,2} \w{3} 20\d\d\b',page)))
    if not total or len(dates)<2:raise ValueError('Listing format changed')
    return dict(area,count=int(total[1].replace(',','')),dates=dates[:5])

def bls():
    s=clean(read(BLS))
    pay=re.search(r'median annual wage for physicists was \$([\d,]+) in (\w+ 20\d\d)',s,re.I)
    growth=re.search(r'employment of physicists and astronomers is projected to (grow|decline) ([\d.]+) percent from (20\d\d) to (20\d\d)',s,re.I)
    openings=re.search(r'([\d,]+) openings for physicists and astronomers are projected each year',s,re.I)
    if not all((pay,growth,openings)):raise ValueError('Report format changed')
    return dict(salary=int(pay[1].replace(',','')),year=pay[2],growth=('-' if growth[1].lower()=='decline' else '')+growth[2],
                start=growth[3],end=growth[4],openings=int(openings[1].replace(',','')))

def refresh(force=False):
    failures=[]
    def pull(name,hours,fetch):
        if not force and MarketSnapshot.objects.filter(source=name,captured__gte=now()-timedelta(hours=hours)).exists():return False
        try:
            result=fetch()
            dt=now()
            MarketSnapshot.objects.update_or_create(source=name,day=dt.date(),defaults=dict(payload=result,captured=dt))
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            failures.append(name)
            log.warning('Skipped %s (%s)',name,type(exc).__name__)
        return True
    for slug in BOARDS:pull('board:'+slug,1,lambda:jobs(slug))
    pull('bls',24,bls)
    last=0
    def get_area(area):
        nonlocal last
        time.sleep(max(0,3.2-(time.monotonic()-last)))
        last=time.monotonic()
        return research(area)
    for area in SEED['research']:pull('area:'+area['key'],12,lambda:get_area(area))
    MarketSnapshot.objects.exclude(source='jsearch45').filter(day__lt=(now()-timedelta(days=90)).date()).delete()
    return failures

def dashboard():
    stamp=now()
    latest={}
    history={}
    for item in MarketSnapshot.objects.exclude(source__startswith='jsearch45'):
        latest.setdefault(item.source,item)
        if item.source.startswith('board:') and item.day<stamp.date():
            history.setdefault(item.day.isoformat(),{})[item.source]=len(item.payload)
    current={k:v for k,v in latest.items() if k.startswith('board:') and stamp-v.captured<timedelta(hours=24)}
    listings=[dict(j,checked=v.captured.isoformat()) for v in current.values() for j in v.payload]
    areas=[]
    for area in SEED['research']:
        snap=latest.get('area:'+area['key'])
        areas.append(snap.payload if snap else area)
    series=[dict(day=k,count=sum(v[s] for s in current)) for k,v in sorted(history.items()) if current and current.keys()<=v.keys()]
    if current:series.append(dict(day=stamp.date().isoformat(),count=len(listings)))
    report=latest.get('bls')
    return dict(jobs=listings if current else SEED['jobs'],sample=not bool(current),asof=SEED['asof'],
        sources=len(current),total=len(BOARDS),series=series[-30:],research=areas,report=report.payload if report else REPORT,
        reportDate=report.captured.date().isoformat() if report else SEED['asof'],bls=BLS,aip=AIP,
        checked=min((v.captured.isoformat() for v in current.values()),default=None))

def worker():
    close_old_connections()
    try:refresh()
    finally:close_old_connections()

@never_cache
def market(request):
    if settings.MARKET_AUTO_REFRESH and cache.add('market-check',1,900):
        threading.Thread(target=worker,daemon=True).start()
    return JsonResponse(dashboard())
