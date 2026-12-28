import base64, hashlib, hmac, json, os, re, secrets, struct, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.contrib.auth import get_user_model, login
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST
from cryptography.fernet import InvalidToken

from .models import SecondFactor
from .network import tls_context
from .preferences import vault
from .study import error


def totp(secret, counter):
    key = base64.b32decode(secret)
    digest = hmac.digest(key, struct.pack('>Q', counter), 'sha1')
    start = digest[-1] & 15
    value = int.from_bytes(digest[start:start+4], 'big') & 0x7fffffff
    return f'{value % 1000000:06}'


def sms(number, code=None):
    sid, token, service = (os.getenv('TWILIO_'+k,'') for k in ('ACCOUNT_SID','AUTH_TOKEN','VERIFY_SERVICE_SID'))
    if not (sid and token and re.fullmatch('VA[a-zA-Z0-9]{32}',service)):
        return False
    endpoint = 'VerificationCheck' if code else 'Verifications'
    data = dict(To=number, **({'Code':code} if code else {'Channel':'sms'}))
    auth = base64.b64encode(f'{sid}:{token}'.encode()).decode()
    req = Request(f'https://verify.twilio.com/v2/Services/{service}/{endpoint}',
                  urlencode(data).encode(), {'Authorization':'Basic '+auth})
    try:
        with urlopen(req, timeout=8, context=tls_context()) as res:
            return json.load(res)['status'] == ('approved' if code else 'pending')
    except (OSError, ValueError, KeyError, TypeError):
        return False


def challenge(request,user):
    factor = SecondFactor.objects.filter(user=user).exclude(method='').first()
    if not factor:
        return None
    request.session.cycle_key()
    request.session['pending44'] = [user.pk, int(time.time()), factor.revision, user.get_session_auth_hash()]
    return JsonResponse(dict(factor=factor.method))


def budget(f, now):
    if now - f.window >= 600:
        f.window, f.attempts = now, 0
    f.attempts += 1
    f.save(update_fields=['attempts','window'])
    return f.attempts <= 8


def verify(f, secret, method, code, now):
    if not re.fullmatch('[0-9]{6}',code):
        return False
    if method == 'sms':
        return sms(secret,code)
    for counter in range(now//30-1,now//30+2):
        if counter > f.counter and hmac.compare_digest(totp(secret,counter),code):
            f.counter = counter
            return True
    return False


@sensitive_post_parameters()
@never_cache
@require_POST
@transaction.atomic
def factors(request):
    data = request.POST
    op = data.get('action')
    now = int(time.time())
    pending = request.session.get('pending44')
    expired = error('Sign in again to start a new challenge.',403)
    if op in ('confirm','send'):
        if not pending or now-pending[1]>300:
            return expired
        user = get_user_model().objects.filter(pk=pending[0],is_active=True).first()
        if not user or not hmac.compare_digest(user.get_session_auth_hash(),pending[3]):
            return expired
    elif request.user.is_authenticated:
        user = request.user
    else:
        return expired
    f,_ = SecondFactor.objects.select_for_update().get_or_create(user=user)
    if op=='status':
        return JsonResponse(dict(method=f.method))
    box = vault()
    if not box:
        return error('Configure PHYS_NOTES_VAULT_KEY on the server first.',503)
    if op in ('confirm','send') and (not f.method or f.revision!=pending[2]):
        return expired
    if not budget(f,now):
        return error('Too many attempts. Wait ten minutes.',429)
    def seal(s):
        return box.encrypt(f'{user.pk}:{s}'.encode()).decode()
    def unseal(s):
        owner,value = box.decrypt(s.encode()).decode().split(':',1)
        if owner!=str(user.pk):
            raise InvalidToken()
        return value
    def send(number):
        if now-f.sent<60:
            return error('Wait one minute before requesting another text.',429)
        f.sent=now
        f.save(update_fields=['sent'])
        if not sms(number):
            return error('SMS unavailable. Check the number or use your recovery code.',503)
        return JsonResponse({'ok':True})
    code = data.get('code','').strip()
    if op=='begin' and not f.method:
        if not user.check_password(data.get('password','')):
            return error('Check your current password.',403)
        method = data.get('method')
        if method=='sms':
            secret = data.get('phone','').strip()
            if not re.fullmatch(r'\+[1-9][0-9]{7,14}',secret):
                return error('Include the country code, for example +15551234567.')
            result=send(secret)
            if result.status_code!=200:
                return result
        elif method=='app':
            secret=base64.b32encode(secrets.token_bytes(20)).decode()
        else:
            return error('Choose a method.')
        request.session['setup44']=[method,seal(secret),now,f.revision,user.pk]
        return JsonResponse({'secret':secret if method=='app' else ''})
    invalid=error('Invalid or expired verification code.',403)
    try:
        if op=='enable' and not f.method:
            setup=request.session.get('setup44')
            if not setup or setup[3:]!=[f.revision,user.pk] or now-setup[2]>300:
                return expired
            if not verify(f,unseal(setup[1]),setup[0],code,now):
                return invalid
            request.session.pop('setup44')
            backup=secrets.token_hex(10)
            f.method,f.secret,f.recovery=setup[0],setup[1],make_password(backup)
            f.revision+=1
            f.attempts=0
            f.save()
            return JsonResponse(dict(recovery=backup))
        if not f.method:
            return expired
        if op=='send' or op=='disableText':
            if f.method!='sms':
                return invalid
            return send(unseal(f.secret))
        if op not in ('confirm','disable'):
            return invalid
        if op=='disable' and not user.check_password(data.get('password','')):
            return invalid
        recovery=bool(f.recovery and len(code)==20 and check_password(code,f.recovery))
        if not recovery and not verify(f,unseal(f.secret),f.method,code,now):
            return invalid
    except InvalidToken:
        return error('The account encryption key is unavailable.',503)
    if op=='disable' or recovery:
        f.secret=f.recovery=f.method=''
        f.counter=-1
        f.revision+=1
    f.attempts=0
    f.save()
    if op=='confirm':
        request.session.pop('pending44',None)
        login(request,user)
    return JsonResponse(dict(ok=True,recovered=recovery))
