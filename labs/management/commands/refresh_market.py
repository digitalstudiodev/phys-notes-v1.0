from django.core.management.base import BaseCommand
from labs.trends45 import refresh,loop


class Command(BaseCommand):
    help='Refresh daily JSearch snapshots. Use --watch for a persistent worker.'
    def add_arguments(self,parser):
        parser.add_argument('--watch',action='store_true')
        parser.add_argument('--force',action='store_true')
    def handle(self,*args,**options):
        if options['watch']:return loop()
        self.stdout.write(refresh(options['force']))
