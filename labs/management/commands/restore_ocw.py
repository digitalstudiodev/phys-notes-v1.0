from pathlib import Path
from django.core.management.base import BaseCommand,CommandError
from django.conf import settings
from labs.courses import CAT
from labs.reader import build
from .sync_courses import ingest

class Command(BaseCommand):
    help='Restore the v27 OCW assets from a directory of original course packages.'
    def add_arguments(self,parser):
        parser.add_argument('directory',type=Path)
    def handle(self,directory,**kwargs):
        for key,c in CAT.items():
            path=directory.expanduser()/c['archive']
            if not path.is_file():raise CommandError('Missing '+path.name)
            folder=settings.COURSE_ROOT/key
            folder.mkdir(exist_ok=True,parents=True)
            build(key,path,folder)
            count=ingest(path,folder)
            (folder/(key+'.json')).replace(folder/'reader.json')
            self.stdout.write(f'{key} · {count} indexed')
