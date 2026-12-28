from django.db import migrations
GUIDES=[]
def seed(apps,editor):
    Note=apps.get_model('labs','Note')
    Lesson=apps.get_model('labs','Lesson')
    for title,keys,body in GUIDES:
        n=Note.objects.create(title=title,course='Physics foundations',public=True,body=body)
        n.lessons.set(Lesson.objects.filter(pk__in=keys.split()))
class Migration(migrations.Migration):
    dependencies=[('labs','0011_bookmarks')]
    operations=[migrations.RunPython(seed)]
