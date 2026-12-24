from django.db import migrations
from django.conf import settings
import json
def seed(apps,editor):
    root=settings.BASE
    lessons=json.loads((root/'lessons.json').read_text())['labs']
    excerpts=json.loads((root/'excerpts.json').read_text())
    rows=(root/'equations.txt').read_text().splitlines()
    model=apps.get_model('labs','Lesson')
    for lab,source,row in zip(lessons,excerpts,rows,strict=True):
        eq,body,problem,solution,reasoning,transfer,answer=row.split('|')
        model.objects.filter(pk=lab['id'],formula='',simulation=lab['id']).update(
            equation=eq,derivation=body,problem=problem,solution=float(solution),reasoning=reasoning,
            transfer=transfer,transfer_answer=float(answer),excerpt=source[0],citation=source[1],textbook_url=source[2])
class Migration(migrations.Migration):
    dependencies=[('labs','0008_careers_reader')]
    operations=[migrations.RunPython(seed)]
