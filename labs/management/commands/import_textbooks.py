import json
import time
from pathlib import Path
from collections import deque
from django.core.management.base import BaseCommand
from labs.textbooks import SUBJECTS, key, children, parse, fetch, locate, sync, catalog


def build(load):
    data={'roots':{},'items':{}}
    todo=deque()
    for sub,name in SUBJECTS.items():
        root='https://'+sub+'.libretexts.org/Bookshelves'
        data['roots'][sub]=key(root)
        todo.append((key(root),dict(title=name,url=root,parent=''),0))
    while todo:
        k,node,depth=todo.popleft()
        if k in data['items']:
            continue
        data['items'][k]=node
        doc=load(node['url'],depth)
        if not doc:
            continue
        page=parse(doc,node['url'])
        node.update(checked=page['checked'],children=list(page['children']))
        if depth>=2:
            node.update({a:b for a,b in page.items() if a!='children'})
        for child,v in page['children'].items():
            todo.append((child,dict(v,parent=k),depth+1))
    return data


class Command(BaseCommand):
    help='Refresh bookshelf index or prefetch the next uncached LibreTexts sections'
    def add_arguments(self,parser):
        parser.add_argument('--index',type=Path)
        parser.add_argument('--limit',type=int,default=25)
        parser.add_argument('--root')
        parser.add_argument('--refresh',action='store_true')

    def handle(self,*args,**opt):
        if opt['index']:
            def load(url,depth):
                if depth>1:
                    return
                time.sleep(1)
                return fetch(url+'/')
            data=build(load)
            opt['index'].write_text(json.dumps(data,ensure_ascii=False))
            return
        from labs.models import TextbookPage
        todo=deque([opt['root']] if opt['root'] else catalog()['roots'].values())
        seen=set()
        count=0
        while todo and count<opt['limit']:
            k=todo.popleft()
            if k in seen:
                continue
            seen.add(k)
            node=TextbookPage.objects.filter(pk=k).values_list('page',flat=True).first() or locate(k)
            if not node:
                continue
            if not node.get('checked') or opt['refresh'] and node.get('parent'):
                count+=1
                time.sleep(1)
                try:
                    node=sync(k,node)
                except (ValueError,OSError):
                    self.stderr.write('Skipped '+node['url'])
            todo.extend(node.get('children',[]))
        self.stdout.write(f'{count} pages requested')
