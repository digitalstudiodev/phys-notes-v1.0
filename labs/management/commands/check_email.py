import os
from email.utils import parseaddr
from django.core.mail import get_connection, send_mail
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.conf import settings
from labs.accounts import mail_failure


class Command(BaseCommand):
    help='Check mail settings. Use --connect for SMTP authentication or --to ADDRESS for one delivery test.'
    def add_arguments(self,parser):
        parser.add_argument('--connect',action='store_true')
        parser.add_argument('--to')

    def handle(self,*args,**options):
        try:
            validate_email(parseaddr(settings.DEFAULT_FROM_EMAIL)[1])
            if options['to']:
                validate_email(options['to'])
        except ValidationError:
            raise CommandError('Check DEFAULT_FROM_EMAIL and the test recipient.')
        self.stdout.write('Local .env file '+('present' if (settings.BASE/'.env').is_file() else 'absent'))
        if not os.environ.get('SECRET_KEY'):
            self.stderr.write('No stable SECRET_KEY. Codes and login sessions can fail between processes or after restarts.')
        if os.environ.get('DYNO') and 'sqlite' in settings.DATABASES['default']['ENGINE']:
            self.stderr.write('SQLite is local to each dyno. Sessions, verification codes and content are not shared or persistent across dynos.')
        smtp=settings.EMAIL_BACKEND=='django.core.mail.backends.smtp.EmailBackend'
        self.stdout.write('Backend '+settings.EMAIL_BACKEND)
        if smtp:
            self.stdout.write('SMTP authentication '+('configured' if settings.EMAIL_HOST_USER else 'not configured'))
            tls=settings.EMAIL_USE_TLS
            ssl=settings.EMAIL_USE_SSL
            mode='SSL' if ssl else 'STARTTLS' if tls else 'unencrypted'
            self.stdout.write(f'SMTP port {settings.EMAIL_PORT}, {mode}')
            if settings.EMAIL_HOST in ('localhost','127.0.0.1','::1'):
                self.stderr.write('Local relay selected. Configure EMAIL_HOST if you do not run a local SMTP service.')
            if bool(settings.EMAIL_HOST_USER)!=bool(settings.EMAIL_HOST_PASSWORD):
                raise CommandError('Set both EMAIL_HOST_USER and EMAIL_HOST_PASSWORD for authenticated SMTP.')
            if settings.EMAIL_HOST_USER and not (ssl or tls):
                raise CommandError('Enable TLS or SSL before using SMTP credentials.')
            if settings.EMAIL_PORT==465 and not ssl:
                raise CommandError('Port 465 normally requires EMAIL_USE_SSL=true.')
        else:
            self.stdout.write('Non-SMTP backend. Console, file, memory and dummy backends cannot deliver to inboxes.')
        if not (options['connect'] or options['to']):
            self.stdout.write('Configuration inspected. No connection attempted.')
            return
        try:
            with get_connection(fail_silently=False) as connection:
                if options['to']:
                    sent=send_mail('Phys Notes delivery test','Your Phys Notes email test reached this mailbox.',
                                   settings.DEFAULT_FROM_EMAIL,[options['to']],connection=connection)
                    if not sent:raise CommandError('Backend did not accept the message.')
                    self.stdout.write('Backend accepted the test. Confirm arrival at the destination.')
                else:
                    self.stdout.write('Backend opened. No message sent.')
        except (OSError,ValueError,ImportError) as exc:
            raise CommandError(mail_failure(exc)) from None
