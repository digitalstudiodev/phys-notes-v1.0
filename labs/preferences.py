import base64, io, os, re
from cryptography.fernet import Fernet, InvalidToken
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from PIL import Image, ImageOps
from django.db import transaction,IntegrityError
from .accounts import METHODS,TOPICS,consume,INVALID,User
from .models import AccountPreferences
from .study import error


def vault():
    try:
        return Fernet(os.environ.get('PHYS_NOTES_VAULT_KEY',''))
    except (TypeError, ValueError):
        return None


def user_key(user):
    token=AccountPreferences.objects.filter(user=user).values_list('encrypted_key',flat=True).first()
    box=vault()
    if not token or not box:return ''
    try:
        owner,key=box.decrypt(token.encode()).decode().split(':',1)
        return key if owner==str(user.pk) else ''
    except (InvalidToken,ValueError):
        return ''


def portrait(file):
    if file.size>5_000_000:raise ValueError
    with Image.open(file,formats=['JPEG','PNG','WEBP']) as image:
        if image.width*image.height>20_000_000:raise ValueError
        thumb=ImageOps.fit(ImageOps.exif_transpose(image).convert('RGB'),(192,192))
        buf=io.BytesIO()
        thumb.save(buf,'JPEG',quality=85)
        return 'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()


def preferences(request,profile):
    user=request.user
    f=request.POST
    account,_=AccountPreferences.objects.select_for_update().get_or_create(user=user)
    box=vault()
    if f['action']=='notifications':
        account.notifications={k:f.get(k)=='1' for k in TOPICS}
        account.save(update_fields=['notifications'])
    if f['action']=='loginMethod':
        method=f.get('method')
        if method not in METHODS:return error('Select a sign-in method.')
        if method!='username' and (not account.verified_email or user.email.lower()!=account.verified_email):
            return error('Verify your email in Profile first.')
        if not user.check_password(f.get('currentPassword','')):return error('Check your current password.')
        account.login_method=method
        account.save(update_fields=['login_method'])
    if f['action']=='updateKey':
        key=f.get('apiKey','').strip()
        if f.get('remove')=='1':account.encrypted_key=''
        elif not box:return error('The administrator must configure encrypted key storage.',503)
        elif not re.fullmatch(r'sk-[a-zA-Z0-9_-]{16,500}',key):return error('Check the OpenAI API key format.')
        else:account.encrypted_key=box.encrypt(f'{user.pk}:{key}'.encode()).decode()
        account.save(update_fields=['encrypted_key'])
    if f['action']=='updateAccount':
        name=f.get('name','').strip()
        headline=f.get('headline','').strip()
        email=f.get('email','').strip().lower()
        phone=f.get('phone','').strip()
        if not 1<=len(name)<=100 or len(headline)>140 or len(email)>254:
            return error('Check your display name, headline and email length.')
        if phone and (not re.fullmatch(r'[+0-9() .-]{7,32}',phone) or not 7<=sum(c.isdigit() for c in phone)<=15):
            return error('Check the phone number.')
        try:
            if email:validate_email(email)
        except ValidationError:
            return error('Check the email address.')
        if request.FILES.get('photo'):
            try:profile.photo=portrait(request.FILES['photo'])
            except (ValueError,OSError,Image.DecompressionBombError,SyntaxError):
                return error('Use a JPEG, PNG or WebP up to 5 MB and 20 megapixels.')
        elif f.get('removePhoto')=='1':profile.photo=''
        if email!=user.email.lower() or (email and email!=account.verified_email and f.get('code')):
            if not email:return error('Enter a valid email address.')
            if not user.check_password(f.get('currentPassword','')):return error('Enter your current password to change email.')
            if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():return error('Email already in use.')
            if not consume(request,email,'change'):return error(INVALID)
            try:
                with transaction.atomic():
                    account.verified_email=email
                    account.save(update_fields=['verified_email'])
            except IntegrityError:return error('Email already in use.')
        profile.name=name
        profile.details={**profile.details,'headline':headline}
        profile.save(update_fields=['name','details','photo'])
        user.email=email
        user.save(update_fields=['email'])
        account.phone=phone
        account.save(update_fields=['phone'])
    return JsonResponse(dict(method=account.login_method,verified=bool(account.verified_email and account.verified_email==user.email.lower()),
        topics={k:account.notifications.get(k,True) for k in TOPICS},name=profile.name,headline=profile.details.get('headline',''),
        photo=profile.photo,email=user.email,phone=account.phone,configured=bool(box),
        saved=bool(account.encrypted_key),usable=bool(user_key(user))))
