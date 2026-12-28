from django.core.management.base import BaseCommand
from labs.reading_room import news,ReadingSource


class Command(BaseCommand):
    help='Index the latest six Phys.org feeds for the reading room.'

    def handle(self,*args,**kwargs):
        items=ReadingSource.objects.filter(provider='Phys.org')
        before=items.count()
        news()
        self.stdout.write(f'{items.count()-before} new stories, {items.count()} indexed.')
