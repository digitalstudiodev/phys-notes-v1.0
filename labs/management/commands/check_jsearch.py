import json
from django.core.management.base import BaseCommand, CommandError
from labs.feeds import listings
from django.test import RequestFactory


class Command(BaseCommand):
    help='Run a JSearch refresh without printing keys, URLs or response bodies.'

    def handle(self,**options):
        response=listings(RequestFactory().get('/openings/',{'q':'physics'}),'jobs')
        data=json.loads(response.content)
        code=data['status']
        if code!='ok':
            raise CommandError('JSearch status '+code+(' (HTTP '+str(data['http'])+')' if 'http' in data else ''))
        if not data['items']:raise CommandError('JSearch returned no verified LinkedIn or Indeed postings.')
        self.stdout.write('JSearch OK. LinkedIn and Indeed matches: '+str(len(data['items'])))
