from django.views.decorators.clickjacking import xframe_options_sameorigin
import json, re
from django.core.wsgi import get_wsgi_application
from django.conf import settings
from django.urls import path
from django.http import HttpResponse, JsonResponse
from django.contrib.auth import logout
from labs.accounts import access,send_code
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from labs.models import Notebook,StudentNote,StorageIdentity

@never_cache
@ensure_csrf_cookie
@xframe_options_sameorigin
def home(request):
    return web44.public(request)

@sensitive_post_parameters("password","password1","password2","code")
@never_cache
@require_POST
def api(request):
    data=request.POST
    action=data.get('action')
    if action=='SendCode':return send_code(request)
    if action in ('Join','Sign in'):
        failure=access(request)
        if failure is not None:return failure
    elif action=='Logout':
        logout(request)
    records={}
    saved_notes=[]
    if request.user.is_authenticated:
        book,_=Notebook.objects.get_or_create(owner=request.user)
        records=book.records
        visible=StudentNote.objects.filter(library=True,owner__is_active=True)
        if action=='note-save':
            value=data.get('note','')
            if not re.fullmatch('[0-9]{1,15}',value) or not visible.filter(pk=value).exists():
                return JsonResponse({'error':'Note not found.'},status=404)
            if data.get('saved')=='1':
                request.user.community_bookmarks.add(int(value))
            else:
                request.user.community_bookmarks.remove(int(value))
        saved_notes=list(visible.filter(bookmarked_by=request.user).values_list('id',flat=True))
        if action=='write':
            key=data.get('key','')
            if not re.fullmatch('[a-z0-9-]{1,50}',key) or (key not in records and len(records)>=500):
                return JsonResponse({'error':'Invalid lab'},status=400)
            record=records.setdefault(key,{})
            for field in ('saved','score','notes','checkpoint','assessment','reflection','result'):
                if field in data:
                    record[field]=data[field][:5000]
            book.save()
    elif action in ('write','note-save'):
        return JsonResponse({'error':'Sign in again to save.'},status=403)
    space=StorageIdentity.objects.get_or_create(owner=request.user)[0].namespace.hex if request.user.is_authenticated else ''
    return JsonResponse({'space':space,'name':request.user.get_username(),'records':records,'owner':request.user.is_superuser,'savedNotes':saved_notes})

urlpatterns=[path('',home),path('api/',api)]

from django.contrib import admin
from labs import resources
from labs.admin import studio
urlpatterns += [path('admin/',studio),path('admin/',admin.site.urls),path('articles/',resources.articles),
                path('college/',resources.college),path('catalog/',resources.catalog)]
urlpatterns += [path('graph-preview/',resources.graph)]
from labs.market import market
urlpatterns += [path('market/',market)]

from labs.trivia import trivia
urlpatterns += [path("trivia/<slug:slug>/", trivia)]

from labs.study import study
urlpatterns += [path("study/",study)]

from labs.reviews import reviews, document
urlpatterns += [path('reviews/',reviews),path('documents/<str:kind>/<int:pk>/',document)]

from labs.community import community, student_notes, download_note
urlpatterns += [path('community/',community),path('my-notes/',student_notes),
                path('my-notes/<int:pk>/',download_note)]

from labs.feeds import listings
urlpatterns += [path('openings/',listings,{'kind':'jobs'}),path('opportunities/',listings,{'kind':'research'})]
from labs.community import portfolio_file
urlpatterns += [path('portfolio/<str:kind>/<int:pk>/',portfolio_file)]

from django.http import Http404
from labs.models import Profile

def public_profile(request,username):
    if not Profile.objects.filter(user__username=username,user__is_active=True,public=True).exists():
        raise Http404
    return home(request)

urlpatterns += [path('in/<str:username>',public_profile),path('in/<str:username>/',public_profile)]

urlpatterns += [path('articles/'+kind+'/',resources.reading,{'kind':kind}) for kind in resources.EXTRA_FEEDS]
from labs import courses
urlpatterns += [path('courses/',courses.courses),path('verify/<uuid:token>/',courses.verify)]
urlpatterns += [path('materials/<slug:key>/',courses.materials),path('materials/<slug:key>/<slug:file>/',courses.materials)]
from labs.reader import reader
urlpatterns += [path('reader/<slug:key>/',reader)]
from labs.studio27 import studio
urlpatterns.append(path('studio27/',studio))
from labs.reader import extracted
urlpatterns += [path('reading/<slug:digest>/',extracted),path('scan/<slug:digest>/<int:page>/',extracted)]
from labs.reading_room import room
urlpatterns.append(path('reading-room/',room))
from labs import library
urlpatterns += [path('library/',library.library),path('library/file/<int:pk>/',library.content),path('library/assets/<str:name>',library.asset)]

def companion_archive(request):
    from io import BytesIO
    from zipfile import ZipFile, ZIP_DEFLATED
    from django.http import FileResponse
    buffer=BytesIO()
    with ZipFile(buffer,'w',ZIP_DEFLATED) as archive:
        for filename in ('bridge.py','example.json','README.md'):
            archive.write(settings.BASE/'companion'/filename,filename)
    buffer.seek(0)
    return FileResponse(buffer,as_attachment=True,filename='Phys-Notes-Companion-v38.zip')


urlpatterns.append(path('personal-companion/',companion_archive))

from labs import textbooks
urlpatterns += [
    path('textbooks/', textbooks.library),
    path('textbooks/progress/', textbooks.progress),
    path('textbooks/<str:k>/', textbooks.library),
]
from labs.collections40 import collection
urlpatterns.append(path('study-collections/',collection))

from labs.discussions import discussion
urlpatterns.append(path('discussion/',discussion))

from labs import web44, factors
urlpatterns += [path('learn/<path:key>/',web44.public),path('factor/',factors.factors),
    path('support/',web44.support),path('physics-ai/',web44.assistant),path('match/',web44.match)]
urlpatterns += [path(k,web44.public,{'key':k}) for k in ('robots.txt','sitemap.xml','llms.txt')]

from labs.studio45 import studio as folder_studio
urlpatterns.append(path('folder-studio/',folder_studio))
from labs.trends45 import trends
urlpatterns.append(path('market-trends/',trends))
