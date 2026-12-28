import os, secrets
from pathlib import Path
BASE = Path(__file__).resolve().parent
from labs.mail_config import load_env
load_env(BASE/'.env',os.environ)
DEBUG = not os.getenv('DYNO') and os.getenv('DEBUG','1') == '1'
SECRET_KEY = os.getenv('SECRET_KEY') or (secrets.token_hex(48) if DEBUG else os.environ['SECRET_KEY'])
if os.getenv('DYNO'):
    SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO','https')
ALLOWED_HOSTS = os.getenv('HOSTS','localhost,127.0.0.1,[::1],www.phys-notes.com,phys-notes.com,phys-notes-e0f3e8904f00.herokuapp.com,phys-notes.jose-dom.com').split(',')
ROOT_URLCONF = 'server'
INSTALLED_APPS = ['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','labs']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
DATABASES = {'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE/'db.sqlite3'}}
DB_URL = os.getenv('PHYS_NOTES_DATABASE_URL') or (os.getenv('DATABASE_URL') if os.getenv('DYNO') else None)
if DB_URL:
    import dj_database_url
    DATABASES['default']=dj_database_url.parse(DB_URL,conn_max_age=60,conn_health_checks=True)
AUTH_PASSWORD_VALIDATORS = [{'NAME':'django.contrib.auth.password_validation.'+v} for v in ['UserAttributeSimilarityValidator','MinimumLengthValidator','CommonPasswordValidator','NumericPasswordValidator']]
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
INSTALLED_APPS += ['django.contrib.admin','django.contrib.messages','django.contrib.staticfiles']
MIDDLEWARE += ['django.contrib.messages.middleware.MessageMiddleware']
STATIC_URL='/static/'
TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','APP_DIRS':True,
            'OPTIONS':{'context_processors':['django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
TIME_ZONE='America/New_York'
USE_TZ=True
TEMPLATES[0]['DIRS']=[BASE/'templates']
SITE_URL=os.getenv('SITE_URL','http://127.0.0.1:8000' if DEBUG else 'https://www.phys-notes.com').rstrip('/')
STATIC_ROOT=BASE/'staticfiles'
MARKET_AUTO_REFRESH=os.getenv('MARKET_AUTO_REFRESH','1')=='1'
COURSE_ROOT = Path(os.getenv('COURSE_ROOT',BASE/'course_store'))

from labs.mail_config import mail_settings
globals().update(mail_settings(os.environ))

LIBRARY_FILE_MB=int(os.getenv('LIBRARY_FILE_MB','100'))
LIBRARY_USER_MB=int(os.getenv('LIBRARY_USER_MB','500'))

# The included educational reader includes CC BY-NC and BY-NC-SA pages.
TEXTBOOK_ALLOW_NC = os.getenv('TEXTBOOK_ALLOW_NC','1') == '1'
