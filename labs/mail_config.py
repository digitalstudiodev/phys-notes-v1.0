"""Mail settings shared by the web app and SMTP diagnostics."""
from django.core.exceptions import ImproperlyConfigured


LOCAL_KEYS={
    "TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_VERIFY_SERVICE_SID","PHYS_NOTES_VAULT_KEY","OPENAI_MODEL",
    'JSEARCH_API_KEY','RAPIDAPI_KEY','OPENWEBNINJA_API_KEY','JSEARCH_PROVIDER',
    'EMAIL_BACKEND','EMAIL_HOST','EMAIL_PORT','EMAIL_HOST_USER','EMAIL_HOST_PASSWORD',
    'EMAIL_USE_SSL','EMAIL_USE_TLS','EMAIL_TIMEOUT','DEFAULT_FROM_EMAIL','SITE_URL','SECRET_KEY',
}


def load_env(path,env):
    if not path.is_file():
        return
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        name,sep,value=line.strip().removeprefix('export ').partition('=')
        name=name.strip()
        if not sep or name not in LOCAL_KEYS:
            continue
        value=value.strip()
        if len(value)>1 and value[0]==value[-1] and value[0] in (chr(34),chr(39)):
            value=value[1:-1]
        env.setdefault(name,value)


def mail_settings(env):
    def get(key, default=''):
        return env.get(key,default).strip()

    def switch(key, fallback):
        raw=get(key).lower()
        if not raw:
            return fallback
        if raw in ('true','yes','1','on'):
            return True
        if raw in ('false','no','0','off'):
            return False
        raise ImproperlyConfigured(key+' must be true or false.')

    port=int(get('EMAIL_PORT') or ('465' if switch('EMAIL_USE_SSL',False) else '587'))
    ssl=switch('EMAIL_USE_SSL',port==465)
    tls=switch('EMAIL_USE_TLS',not ssl and port!=25)
    if tls and ssl:
        raise ImproperlyConfigured('Choose either EMAIL_USE_SSL or EMAIL_USE_TLS.')
    host=get('EMAIL_HOST','localhost')
    return dict(EMAIL_BACKEND=get('EMAIL_BACKEND','django.core.mail.backends.smtp.EmailBackend'),
                EMAIL_HOST=host,EMAIL_PORT=port,EMAIL_USE_SSL=ssl,EMAIL_USE_TLS=tls,
                EMAIL_HOST_USER=get('EMAIL_HOST_USER'),EMAIL_HOST_PASSWORD=env.get('EMAIL_HOST_PASSWORD',''),
                EMAIL_TIMEOUT=int(get('EMAIL_TIMEOUT') or '12'),
                DEFAULT_FROM_EMAIL=get('DEFAULT_FROM_EMAIL','Phys Notes <notifications@phys-notes.com>'))
