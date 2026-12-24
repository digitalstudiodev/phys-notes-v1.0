import json
from django.db import migrations
from django.conf import settings

def load(apps, editor):
    Lesson=apps.get_model('labs','Lesson')
    Note=apps.get_model('labs','Note')
    doc=json.loads((settings.BASE/'lessons.json').read_text())
    for i,l in enumerate(doc['labs']):
        prompt,a,b,c=l['choices'].split('|')
        one,two,text=doc['readings'].get(l['id'],['','',''])
        Lesson.objects.create(slug=l['id'],position=i,prompt=prompt,correct=a,alternative_one=b,alternative_two=c,
            reading=text,reference_one='https://landgreen.github.io/physics/'+('notes/'+one+'/' if one else ''),
            reference_two='https://hyperphysics.phy-astr.gsu.edu/hbase/'+(two or 'index')+'.html',
            **{k:l[k] for k in ('title','question','field','level','law','challenge')})
    for course,title,body,key in doc['studies']:
        Note.objects.create(course=course,title=title,body=body,public=True).lessons.add(key)
    for r in json.loads((settings.BASE/'college.json').read_text()):
        n=Note.objects.create(course=r['group'],title=r['title'],body=r['note'],url=r['url'])
        if r['lab']: n.lessons.add(r['lab'])

class Migration(migrations.Migration):
    dependencies=[('labs','0003_studio')]
    operations=[migrations.RunPython(load)]
