import os, secrets
from pathlib import Path
BASE = Path(__file__).resolve().parent
# Only read job configuration from the local file. Deployment variables take precedence.
job_env = BASE / '.env'
if job_env.is_file():
    for line in job_env.read_text(encoding='utf-8-sig').splitlines():
        name,sep,value=line.strip().removeprefix('export ').partition('=')
        if sep and name.strip() in {'JSEARCH_API_KEY','RAPIDAPI_KEY','OPENWEBNINJA_API_KEY','JSEARCH_PROVIDER'}:
            os.environ.setdefault(name.strip(),value.strip().strip(chr(34)+chr(39)))
DEBUG = os.getenv('DEBUG','1') == '1'
SECRET_KEY = os.getenv('SECRET_KEY') or (secrets.token_hex(48) if DEBUG else os.environ['SECRET_KEY'])
ALLOWED_HOSTS = os.getenv('HOSTS','localhost,127.0.0.1,[::1],www.phys-notes.com,phys-notes.com,phys-notes-e0f3e8904f00.herokuapp.com,phys-notes.jose-dom.com').split(',')
ROOT_URLCONF = 'server'
INSTALLED_APPS = ['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','labs']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
DATABASES = {'default':{'ENGINE':'django.db.backends.sqlite3','NAME':BASE/'db.sqlite3'}}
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
