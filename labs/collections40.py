import json
import re
from uuid import uuid4
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from .models import StudyCollection
from .courses import CAT

@require_POST
@never_cache
@transaction.atomic
def collection(request):
    if not request.user.is_authenticated:
        return JsonResponse({},status=403)
    topic=request.POST.get('topic','')
    if topic!='graphs' and topic not in CAT:
        return JsonResponse({},status=404)
    row,_=StudyCollection.objects.select_for_update().get_or_create(owner=request.user,topic=topic)
    action=request.POST.get('action','list')
    if action=='add':
        raw=request.POST.get('entry','')
        try:
            if len(raw)>12000 or len(row.entries)>=500:
                raise ValueError()
            item=json.loads(raw)
            if not isinstance(item,dict) or not isinstance(item.get('title'),str):
                raise ValueError()
            if topic=='graphs':
                if not re.fullmatch(r'\d+-\d+-\d+',str(item.get('equation',''))):
                    raise ValueError()
            elif not all(isinstance(item.get(k),str) for k in ('quote','note','path')) or not item['quote'].strip():
                raise ValueError()
        except ValueError:
            return JsonResponse({},status=400)
        row.entries.insert(0,dict(item,uid=uuid4().hex))
    elif action=='remove':
        row.entries=[e for e in row.entries if e['uid']!=request.POST.get('uid')]
    elif action!='list':
        return JsonResponse({},status=400)
    if action!='list':
        row.save(update_fields=['entries'])
    return JsonResponse({'items':row.entries})
