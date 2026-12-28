from django.test import SimpleTestCase,override_settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from unittest.mock import patch
from io import StringIO
from smtplib import SMTPAuthenticationError
from .accounts import deliver
from .mail_config import mail_settings

class EmailConfigTests(SimpleTestCase):
    def test_modes(self):
        cfg=mail_settings({'EMAIL_USE_SSL':'true'})
        self.assertEqual(cfg['EMAIL_PORT'],465)
        self.assertFalse(cfg['EMAIL_USE_TLS'])
        self.assertTrue(mail_settings({'EMAIL_PORT':'465'})['EMAIL_USE_SSL'])
        self.assertTrue(mail_settings({'EMAIL_USE_TLS':'yes'})['EMAIL_USE_TLS'])
        self.assertFalse(mail_settings({'EMAIL_USE_TLS':'False'})['EMAIL_USE_TLS'])
        with self.assertRaises(ImproperlyConfigured):
            mail_settings({'EMAIL_USE_SSL':'1','EMAIL_USE_TLS':'true'})

    @patch('labs.accounts.send_mail',side_effect=SMTPAuthenticationError(535,b'sensitive provider info'))
    def test_no_secrets_in_logs(self,send):
        with self.assertLogs('labs.accounts') as logs:
            self.assertFalse(deliver('me@example.org','code','test'))
        self.assertIn('authentication rejected',str(logs.output))
        self.assertNotIn('sensitive',str(logs.output))

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend',EMAIL_HOST_USER='test',EMAIL_HOST_PASSWORD='')
    def test_partial(self):
        with self.assertRaises(CommandError):
            call_command('check_email',stdout=StringIO(),stderr=StringIO())

    def test_dotenv(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from .mail_config import load_env
        with TemporaryDirectory() as directory:
            path=Path(directory)/'.env'
            path.write_text('export EMAIL_HOST="smtp.example.org"\nEMAIL_HOST_USER=learner\nEMAIL_HOST_PASSWORD="pass#=word"\nEMAIL_PORT=465\nDEFAULT_FROM_EMAIL=user@example.org\nIGNORED=other\n')
            env={'EMAIL_HOST':'configured.example.org'}
            load_env(path,env)
            self.assertNotIn('IGNORED',env)
            cfg=mail_settings(env)
            self.assertTrue(cfg['EMAIL_USE_SSL'])
            self.assertEqual(cfg['EMAIL_HOST'],'configured.example.org')
            self.assertEqual(cfg['DEFAULT_FROM_EMAIL'],'user@example.org')
            self.assertEqual(cfg['EMAIL_HOST_PASSWORD'],'pass#=word')
