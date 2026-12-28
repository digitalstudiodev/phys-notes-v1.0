import re
import zipfile
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum,F
from django.http import JsonResponse, FileResponse, StreamingHttpResponse, Http404,HttpResponse
from django.utils.http import content_disposition_header
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST,require_http_methods
from .accounts import notify
from .models import LibraryItem as Item, LibraryAccess as Grant, LibraryBlock as Block
from .study import error

MB=1024*1024
FORMATS=set('pdf doc docx xls xlsx ppt pptx odt ods odp rtf csv tsv txt md tex py ipynb json zip mp3 m4a aac wav ogg flac mp4 webm mov m4v avi mkv jpg jpeg png webp gif'.split())
MEDIA={'mp4':'video/mp4','m4v':'video/mp4','webm':'video/webm','mov':'video/quicktime','mp3':'audio/mpeg','m4a':'audio/mp4','wav':'audio/wav','aac':'audio/aac','flac':'audio/flac','ogg':'audio/ogg','jpg':'image/jpeg','jpeg':'image/jpeg','png':'image/png','webp':'image/webp','gif':'image/gif'}
User=get_user_model()


def asset(request,name):
    if not re.fullmatch(r'[a-z.-]+[.]m?js',name):raise Http404
    path=settings.BASE/'library_assets'/name
    if not path.is_file():raise Http404
    response=FileResponse(path.open('rb'),content_type='application/javascript')
    response['Cache-Control']='public, max-age=86400'
    return response


def level(item,user):
    if item.owner_id==user.pk:return 'owner'
    ids=[item.pk]
    while item.parent_id:
        item=item.parent
        ids.append(item.pk)
    grants=Grant.objects.filter(item_id__in=ids,member=user)
    if grants.filter(edit=True).exists():return 'editor'
    return 'viewer' if grants.exists() else None


def info(x,user,role=None):
    return dict(id=x.pk,name=x.name,ext=x.ext,size=x.size,parent=x.parent_id,owner=x.owner.username,
        role=role or level(x,user),revision=x.revision,original=bool(x.original_size),updated=x.updated)


def space(user):
    return Item.objects.filter(owner=user).aggregate(total=Sum(F('size')+F('original_size')))['total'] or 0


def valid_file(f,ext):
    if not f or not 0<f.size<=settings.LIBRARY_FILE_MB*MB:return False
    head=f.read(16)
    f.seek(0)
    if ext=='pdf':return head.startswith(b'%PDF-')
    if ext in ('docx','xlsx','pptx'):
        try:
            with zipfile.ZipFile(f) as z:
                required={'docx':'word/document.xml','xlsx':'xl/workbook.xml','pptx':'ppt/presentation.xml'}[ext]
                return required in z.namelist() and len(z.filelist)<10000 and sum(i.file_size for i in z.filelist)<150*MB and not any(i.flag_bits&1 or i.filename.lower().endswith('vbaproject.bin') for i in z.filelist)
        except (ValueError,zipfile.BadZipFile,OSError):return False
        finally:f.seek(0)
    return True


def put_blocks(item,file):
    file.seek(0)
    for index,chunk in enumerate(iter(lambda:file.read(MB),b'')):
        Block.objects.create(item=item,position=index,data=chunk)


def lookup(value,lock=False):
    if not re.fullmatch('[0-9]{1,18}',value):return None
    q=Item.objects.select_for_update() if lock else Item.objects.select_related('owner')
    return q.filter(pk=value).first()


def valid_name(name):
    return 0<len(name)<=180 and name not in ('.','..') and not re.search(r'[\\/\x00-\x1f\x7f]',name)


@never_cache
@require_POST
@transaction.atomic
def library(request):
    user=request.user
    if not user.is_authenticated:return error('Sign in to use Document Library.',403)
    f=request.POST
    op=f.get('action')
    key=f.get('id','')
    read=op in ('list','info','grants')
    item=lookup(key,not read) if key else None
    role=level(item,user) if item else None
    if key and not role:return error('Item unavailable.',404)
    if op=='list':
        shared=f.get('shared')=='1' and not item
        if item and item.ext:return error('Select a folder.')
        if shared:
            rows=Item.objects.filter(grants__member=user)
        elif item:rows=item.children.all()
        else:rows=Item.objects.filter(parent=None,owner=user)
        crumbs=[]
        cur=item
        while cur and level(cur,user):
            crumbs.insert(0,[cur.pk,cur.name])
            cur=cur.parent
        return JsonResponse(dict(items=[info(x,user) for x in rows.select_related('owner').order_by('ext','name')],
            folders=list(Item.objects.filter(owner=user,ext='').values('id','name','parent_id')),
            crumbs=crumbs,role=role or ('viewer' if shared else 'owner'),used=space(user),
            shared=shared or bool(item and role!='owner'),quota=settings.LIBRARY_USER_MB*MB,limit=settings.LIBRARY_FILE_MB*MB))
    if op=='info' and item:return JsonResponse(info(item,user,role))
    name=f.get('name','').strip()
    if op in ('folder','upload','replace'):
        replace=op=='replace'
        if replace:
            if not item or role not in ('owner','editor') or item.ext not in ('pdf','docx','xlsx','csv','txt','md','tex','py','tsv'):
                return error('This file is read only.',403)
            if str(item.revision)!=f.get('revision'):return error('Another change was saved. Download your edits before reopening.',409)
            owner=item.owner
            ext=item.ext
        else:
            if item and (item.ext or role!='owner'):return error('Choose a folder you own.',403)
            if not valid_name(name):return error('Choose a name up to 180 characters without slashes.')
            ext=name.rsplit('.',1)[-1].lower() if op=='upload' and '.' in name else ''
            if op=='upload' and ext not in FORMATS:return error('Unsupported file extension.')
            owner=user
        User.objects.select_for_update().get(pk=owner.pk)
        file=request.FILES.get('file')
        if ext:
            if not valid_file(file,ext):return error(f'Check the format or choose a nonempty file up to {settings.LIBRARY_FILE_MB} MB.')
            if space(owner)+file.size-(item.size if replace and item.original_size else 0)>settings.LIBRARY_USER_MB*MB:return error('Storage limit reached.')
        if replace:
            if item.original_size:item.blocks.filter(original=False).delete()
            else:
                item.blocks.update(original=True)
                item.original_size=item.size
            item.size=file.size
            item.revision+=1
            item.save()
        else:
            item=Item.objects.create(owner=user,name=name,parent=item,ext=ext,size=file.size if ext else 0)
            notify(user,'other','Document Library','A new '+('file' if ext else 'folder')+' was added to your library.','documents')
        if ext:put_blocks(item,file)
        return JsonResponse(info(item,user))
    if not item or role!='owner':return error('Only the owner can manage this item.',403)
    if op=='rename':
        if not valid_name(name) or (item.ext and not name.lower().endswith('.'+item.ext)):return error('Keep the original file extension and use a valid name.')
        item.name=name
        item.save()
    elif op=='move':
        dest=f.get('parent','')
        parent=lookup(dest,True) if dest else None
        if dest and (not parent or parent.owner_id!=user.pk or parent.ext):return error('Choose your own folder.')
        cur=parent
        while cur:
            if cur.pk==item.pk:return error('Cannot move a folder inside itself.')
            cur=cur.parent
        item.parent=parent
        item.save()
    elif op=='delete':
        if item.children.exists():return error('Move or remove the contents first.')
        item.delete()
    elif op in ('share','revoke','grants'):
        if op!='grants':
            member=User.objects.filter(username=f.get('username','').strip(),is_active=True).exclude(pk=user.pk).first()
            if not member:return error('Enter another active member’s exact username.')
            if op=='revoke':item.grants.filter(member=member).delete()
            else:
                grant,new=Grant.objects.update_or_create(member=member,item=item,defaults={'edit':f.get('role')=='editor'})
                if new:notify(member,'other','Shared with you','A member shared a Document Library item with you.','documents/shared')
        return JsonResponse(dict(people=list(item.grants.values('member__username','edit'))))
    else:return error('Unknown action.')
    return JsonResponse(dict(ok=True))


@never_cache
@require_http_methods(['GET','HEAD'])
def content(request,pk):
    if not request.user.is_authenticated:raise Http404
    item=lookup(str(pk))
    if not item or not item.ext:raise Http404
    role=level(item,request.user)
    original=request.GET.get('original')=='1'
    if not role or (original and (role!='owner' or not item.original_size)):raise Http404
    size=item.original_size if original else item.size
    start,end=0,size-1
    value=request.headers.get('Range')
    if value:
        m=re.fullmatch(r'bytes=(\d{0,16})-(\d{0,16})',value)
        if not m or not any(m.groups()):start=size
        elif m[1]:
            start=int(m[1])
            if m[2]:end=min(end,int(m[2]))
        else:start=max(0,size-int(m[2]))
        if start>end:return HttpResponse(status=416,headers={'Content-Range':f'bytes */{size}'})
    def blocks():
        q=item.blocks.filter(original=original,position__range=(start//MB,end//MB)).order_by('position')
        for idx,data in q.values_list('position','data').iterator(chunk_size=1):
            yield bytes(data[max(0,start-idx*MB):end+1-idx*MB])
    inline=item.ext in MEDIA and 'download' not in request.GET
    res=StreamingHttpResponse(blocks() if request.method=='GET' else [],status=206 if value else 200,
        content_type=MEDIA[item.ext] if inline else 'application/octet-stream')
    res['Content-Disposition']=content_disposition_header(not inline,item.name)
    res['Content-Security-Policy']="default-src 'none'; sandbox"
    res['X-Content-Type-Options']='nosniff'
    res['Accept-Ranges']='bytes'
    res['Content-Length']=str(end-start+1)
    if value:res['Content-Range']=f'bytes {start}-{end}/{size}'
    return res
