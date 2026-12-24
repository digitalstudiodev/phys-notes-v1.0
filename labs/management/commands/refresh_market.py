import time
from django.core.management.base import BaseCommand
from labs.market import refresh

class Command(BaseCommand):
    help='Update employer listings, BLS and arXiv. Use --watch for a persistent worker.'
    def add_arguments(self,parser):
        parser.add_argument('--watch',action='store_true')
        parser.add_argument('--force',action='store_true')
    def handle(self,*args,**options):
        force=options['force']
        while True:
            failed=refresh(force)
            self.stdout.write('Refresh finished. Unavailable: '+(', '.join(failed) or 'none'))
            if not options['watch']:break
            force=False
            time.sleep(900)
