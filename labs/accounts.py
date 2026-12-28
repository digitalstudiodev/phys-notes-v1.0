import logging
import secrets
from datetime import timedelta
from smtplib import SMTPException, SMTPAuthenticationError, SMTPRecipientsRefused, SMTPSenderRefused, SMTPNotSupportedError
import ssl, socket
from django.conf import settings
from django.contrib.auth import login, get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import JsonResponse
from django.utils.crypto import salted_hmac, constant_time_compare
from django.utils.timezone import now
from .models import AccountPreferences, EmailChallenge
from .study import error

User=get_user_model()
METHODS=('username','email','token')
TOPICS=('courses','python','experiment','homework','notes','other','following','followers')
INVALID='The code is invalid or expired. Request another code if needed.'


def mail_failure(exc):
    if isinstance(exc,SMTPAuthenticationError):return 'SMTP authentication rejected. Check the username and provider password.'
    if isinstance(exc,SMTPSenderRefused):return 'Sender rejected. Verify DEFAULT_FROM_EMAIL with the provider.'
    if isinstance(exc,SMTPRecipientsRefused):return 'Recipient rejected by SMTP server.'
    if isinstance(exc,socket.gaierror):return 'SMTP host lookup failed. Check EMAIL_HOST.'
    if isinstance(exc,ConnectionRefusedError):return 'SMTP connection refused. Check EMAIL_HOST, EMAIL_PORT and relay availability.'
    if isinstance(exc,TimeoutError):return 'SMTP timeout. Check connectivity, port and encryption settings.'
    if isinstance(exc,(ssl.SSLError,SMTPNotSupportedError)):return 'SMTP encryption failed. Check TLS, SSL, port and server certificate.'
    return 'Email delivery failed (%s, SMTP %s).' % (type(exc).__name__,getattr(exc,'smtp_code','unknown'))


def deliver(email,subject,body):
    logger=logging.getLogger(__name__)
    try:
        if send_mail(subject,body,settings.DEFAULT_FROM_EMAIL,[email],fail_silently=False)==1:
            logger.info('Mail accepted by configured backend.')
            return True
        logger.warning('Email backend accepted no messages.')
    except (SMTPException,OSError,ValueError,ImportError) as exc:
        logger.warning('Phys Notes: %s',mail_failure(exc))
    return False


def notify(user,topic,subject,body,route='dashboard'):
    def send():
        a=AccountPreferences.objects.select_related('user').filter(user_id=user.pk,user__is_active=True).first()
        if not a or not a.verified_email or a.verified_email!=a.user.email.lower():return
        if topic and not a.notifications.get(topic,True):return
        base=settings.SITE_URL.rstrip('/')+'/#'
        deliver(a.verified_email,subject+' · Phys Notes',body+'\n\nOpen Phys Notes: '+base+route+'\nEmail preferences: '+base+'settings')
    transaction.on_commit(send,robust=True)


def address(raw):
    email=raw.strip().lower()
    try:validate_email(email)
    except ValidationError:return ''
    return email if len(email)<=254 else ''


def digest(binding,code):
    return salted_hmac('physnotes.email',binding+':'+code,algorithm='sha256').hexdigest()


def send_code(request):
    email=address(request.POST.get('email',''))
    purpose=request.POST.get('purpose')
    if not email or purpose not in ('signup','change','login'):return error('Enter a valid email address.')
    if purpose=='change' and not request.user.is_authenticated:return error('Sign in first.',403)
    bucket='code35:'+request.META.get('REMOTE_ADDR','')
    cache.add(bucket,0,600)
    if cache.incr(bucket)>50:return error('Too many requests. Try later.',429)
    reply=JsonResponse({'ok':True})
    if purpose=='login':
        if not AccountPreferences.objects.filter(verified_email=email,user__email__iexact=email,login_method='token',user__is_active=True).exists():return reply
    else:
        taken=User.objects.filter(email__iexact=email)
        if purpose=='change':taken=taken.exclude(pk=request.user.pk)
        if taken.exists() or AccountPreferences.objects.filter(verified_email=email).exclude(user_id=request.user.pk if purpose=='change' else None).exists():
            return error('This email address is already in use.')
    binding=secrets.token_hex(24)
    code=f'{secrets.randbelow(100000000):08d}'
    with transaction.atomic():
        EmailChallenge.objects.filter(issued__lt=now()-timedelta(minutes=10)).delete()
        row=EmailChallenge.objects.select_for_update().filter(email=email,purpose=purpose).first()
        if row and row.issued>now()-timedelta(seconds=60):return error('Wait one minute before requesting another code.',429)
        EmailChallenge.objects.update_or_create(email=email,purpose=purpose,defaults=dict(binding=binding,digest=digest(binding,code),issued=now(),attempts=0))
    request.session['email35_'+purpose]=binding
    label={'signup':'create your account','login':'sign in','change':'verify your email address'}[purpose]
    if not deliver(email,'Your Phys Notes verification code',f'Use this code to {label}: {code}\n\nIt expires in 10 minutes. Enter it only in the browser where you requested it. If you did not request it, ignore this message.'):
        EmailChallenge.objects.filter(binding=binding).delete()
        return error('Email could not be sent. Please try again later.',503)
    return reply


def consume(request,email,purpose,code=None):
    binding=request.session.get('email35_'+purpose,'')
    rows=EmailChallenge.objects.filter(email=email,purpose=purpose,binding=binding,issued__gte=now()-timedelta(minutes=10),attempts__lt=5)
    with transaction.atomic():
        row=rows.select_for_update().first()
        if not row:return False
        if not constant_time_compare(row.digest,digest(binding,(code if code is not None else request.POST.get('code','')).strip())):
            rows.update(attempts=F('attempts')+1)
            return False
        return rows.filter(pk=row.pk).delete()[0]==1


def access(request):
    f=request.POST
    email=address(f.get('email',''))
    if f['action']=='Join':
        if not email:return error('A valid email address is required.')
        form=UserCreationForm(f)
        if not form.is_valid():return error(' '.join(str(e) for errors in form.errors.values() for e in errors))
        if not consume(request,email,'signup'):return error(INVALID)
        try:
            with transaction.atomic():
                if User.objects.filter(email__iexact=email).exists():return error('Email already in use.')
                user=form.save(commit=False)
                user.email=email
                user.save()
                AccountPreferences.objects.create(user=user,verified_email=email)
                notify(user,None,'Welcome to Phys Notes','Your account is ready. Explore courses, start a notebook, or choose your email preferences.')
        except IntegrityError:return error('Username or email already in use.')
    else:
        identifier=(f.get('identifier') or f.get('email') or f.get('username','')).strip()
        email=address(identifier)
        denied=error('Check the sign-in details saved in Settings and try again.',403)
        pref=None
        if email:
            pref=AccountPreferences.objects.select_related('user').filter(
                verified_email=email,user__email__iexact=email,user__is_active=True,
                login_method__in=('email','token')).first()
        if pref and pref.login_method=='token':
            credential=f.get('code') or (f.get('password','') if f.get('identifier') else '')
            if not credential or not consume(request,email,'login',credential):return denied
            user=pref.user
        else:
            fields={'username':pref.user.username if pref else identifier,'password':f.get('password','')}
            form=AuthenticationForm(request,data=fields)
            if not form.is_valid():return denied
            user=form.get_user()
            saved=AccountPreferences.objects.filter(user=user).first()
            if (saved.login_method if saved else 'username')!=('email' if pref else 'username'):return denied
    from .factors import challenge
    response=challenge(request,user)
    if response is not None:return response
    login(request,user)
    return None
