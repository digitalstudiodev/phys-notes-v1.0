from django.views.decorators.clickjacking import xframe_options_sameorigin
import json, re
from django.core.wsgi import get_wsgi_application
from django.conf import settings
from django.urls import path
from django.http import HttpResponse, JsonResponse
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from labs.models import Notebook,Note,NoteBookmark

@never_cache
@ensure_csrf_cookie
@xframe_options_sameorigin
def home(request):
    html=(settings.BASE/'index.html').read_text()
    # Only the offline preview uses the bundled study guides.
    html=re.sub(r'const studies=.*?\nfunction heading', 'const studies=[]\nfunction heading',html,flags=re.S)
    return HttpResponse(html)

@require_POST
def api(request):
    data=request.POST
    action=data.get('action')
    if action in ('Join','Sign in'):
        form=UserCreationForm(data) if action=='Join' else AuthenticationForm(request,data=data)
        if not form.is_valid():
            return JsonResponse({'error':' '.join(str(e) for errors in form.errors.values() for e in errors)},status=400)
        login(request,form.save() if action=='Join' else form.get_user())
    elif action=='Logout':
        logout(request)
    records={}
    saved_notes=[]
    if request.user.is_authenticated:
        book,_=Notebook.objects.get_or_create(owner=request.user)
        records=book.records
        visible=Note.objects.all() if request.user.is_superuser else Note.objects.filter(public=True)
        if action=='note-save':
            value=data.get('note','')
            if not re.fullmatch('[0-9]{1,15}',value) or not visible.filter(pk=value).exists():
                return JsonResponse({'error':'Note not found.'},status=404)
            kw=dict(owner=request.user,note_id=int(value))
            if data.get('saved')=='1':
                NoteBookmark.objects.get_or_create(**kw)
            else:
                NoteBookmark.objects.filter(**kw).delete()
        saved_notes=list(NoteBookmark.objects.filter(owner=request.user,note__in=visible).values_list('note_id',flat=True))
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
    return JsonResponse({'name':request.user.get_username(),'records':records,'owner':request.user.is_superuser,'savedNotes':saved_notes})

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
