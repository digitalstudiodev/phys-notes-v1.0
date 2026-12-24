from django.db import migrations
from django.conf import settings
from urllib.parse import quote
import json

def init(apps,editor):
    def lines(name):return (settings.BASE/name).read_text().splitlines()
    def read(name):return json.loads((settings.BASE/name).read_text())
    Lesson=apps.get_model('labs','Lesson')
    apps.get_model('labs','Schedule').objects.get_or_create(pk=1)
    for l,parts,source in zip(read('lessons.json')['labs'],lines('investigations.txt'),read('libre.json'),strict=True):
        intro,example,test=parts.split('|')
        Lesson.objects.filter(pk=l['id']).update(simulation=l['id'],introduction=intro,worked_example=example,
            test_prompt=test,source_name=source[0],source_url=source[1],x_label=l['x'],y_label=l['y'],
            lower=l['min'],upper=l['max'],initial=l['start'])
    for i,line in enumerate(lines('books.txt')):
        title,author,subject,desc,lesson,*links=line.split('|')
        link=links[0] if links else 'https://search.worldcat.org/search?q='+quote(title+' '+author)
        apps.get_model('labs','Book').objects.create(title=title,author=author,subject=subject,description=desc,link=link,
                level='Undergraduate' if i<8 else 'Graduate',lesson_id=lesson)

class Migration(migrations.Migration):
    dependencies=[('labs','0005_calendar_content')]
    operations=[migrations.RunPython(init)]
