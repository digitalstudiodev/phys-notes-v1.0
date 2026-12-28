import json
from pathlib import Path
from django.db import migrations


def expand(apps, schema_editor):
    lessons = apps.get_model('labs', 'Lesson').objects.using(schema_editor.connection.alias)
    rows = json.loads(Path(__file__).with_name('catalog43.json').read_text(encoding='utf8'))
    for row in rows:
        lessons.get_or_create(slug=row['slug'], defaults=row)


class Migration(migrations.Migration):
    dependencies = [('labs', '0032_community_qa')]
    operations = [migrations.RunPython(expand, migrations.RunPython.noop)]
