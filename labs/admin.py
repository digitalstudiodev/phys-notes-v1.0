from django.utils.html import format_html
from django.contrib import admin,messages
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.cache import never_cache
from django.shortcuts import render
from .models import Lesson,StudentNote
from .models import Book
from django import forms
import json
from django.conf import settings

admin.site.site_header='Phys Notes'
admin.site.site_title='Phys Notes Studio'
admin.site.enable_nav_sidebar=False

@never_cache
@staff_member_required
def studio(request):
    if not request.user.is_superuser:return admin.site.index(request)
    context={**admin.site.each_context(request),'title':'Overview','lessons':Lesson.objects.count(),'notes':StudentNote.objects.filter(library=True).count(),
        'recent':StudentNote.objects.filter(library=True).order_by('-updated')[:4]}
    if request.method=='POST' and request.POST.get('diagnostic')=='smtp':
        from io import StringIO
        from django.core.management import call_command, CommandError
        out=StringIO()
        try:
            call_command('check_email',connect=True,stdout=out,stderr=out,no_color=True)
        except CommandError as exc:
            out.write(str(exc))
        context['mail_result']=out.getvalue()
    return render(request,'admin/studio.html',context)

@admin.register(StudentNote)
class SharedNoteAdmin(admin.ModelAdmin):
    list_display=('title','course','updated')
    search_fields=('title','course')
    fields=('title','course','latex','library')
    readonly_fields=('title','course','latex')
    def get_queryset(self,request):
        return super().get_queryset(request).filter(library=True)
    def has_add_permission(self,request):return False
    def has_delete_permission(self,request,obj=None):return False
    def has_change_permission(self,request,obj=None):return request.user.is_superuser


class MaterialForm(forms.ModelForm):
    simulation=forms.ChoiceField(choices=[('', 'Custom graph')]+[(l['id'],l['title']) for l in json.loads((settings.BASE/'lessons.json').read_text())['labs']],required=False)
    class Meta:
        model=Lesson
        fields='__all__'
    def clean(self):
        d=super().clean()
        if not d.get('formula') and not d.get('simulation'):raise forms.ValidationError('Select a simulation or supply a formula.')
        if d.get('slug') in ('discuss','features','report','calculators','profile','people','mentors','mynotes','start','board','jobs','reviews','dashboard','homework','math','notebook','compute','research','map','formulas','careers','college','isle','about','creator','articles','saved','books','studio-preview'):raise forms.ValidationError('This address is reserved.')
        if d.get('slug') and (not d['slug'].islower() or '_' in d['slug']):raise forms.ValidationError('Use a lowercase slug, with hyphens.')
        return d

@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    change_form_template='admin/editor.html'
    form=MaterialForm
    list_display=('title','field','level','position','preview')
    list_filter=('level','field')
    search_fields=('title','question','law','challenge')
    def get_readonly_fields(self,request,obj=None):return ('preview','slug') if obj else ('preview',)
    def has_delete_permission(self,request,obj=None):return bool(obj and obj.pk!='orbit' and super().has_delete_permission(request,obj))
    fieldsets=[('Physics material',{'fields':('preview','slug','title','field','level','position')}),
        ('Investigation',{'fields':('question','introduction','observation','prediction','test_prompt','law','worked_example','challenge')}),
        ('Simulation',{'fields':('simulation','formula','x_label','y_label','lower','upper','initial'),
            'description':'Select a built-in model or enter a formula to override it with a graph. Labels and bounds apply to custom graphs.'}),
        ('Textbook reader',{'fields':('equation','derivation','excerpt','citation','textbook_url')}),
        ('Calculation and transfer',{'fields':('problem','solution','reasoning','transfer','transfer_answer')}),
        ('Quiz',{'fields':('prompt','correct','alternative_one','alternative_two','second_quiz')}),
        ('Further reading',{'fields':('reading','reference_one','reference_two','source_name','source_url')})]
    def preview(self,obj):
        if obj and obj.pk:return format_html('<a href="/#{}" target="_blank">Open saved lab ↗</a>',obj.pk)
        return 'New investigation'

@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display=('title','author','subject','level','partner')
    list_filter=('level','subject')
    search_fields=('title','author')
    @admin.display(boolean=True)
    def partner(self,obj):return bool(obj.affiliate)


from .models import Capstone

@admin.register(Capstone)
class CapstoneAdmin(admin.ModelAdmin):
    list_display=('__str__','submitted','reviewed')
    list_filter=('reviewed',)
    readonly_fields=('enrollment','report','submitted')
    def has_add_permission(self,request):
        return False


from .models import Discussion, DiscussionReport


@admin.register(Discussion)
class DiscussionAdmin(admin.ModelAdmin):
    list_display=('__str__','author','topic','created','hidden','locked','pinned')
    list_filter=('hidden','locked','pinned','topic')
    search_fields=('title','body','author__username')
    readonly_fields=('title','body','author','topic','thread','parent','created')
    actions=('hide_posts','show_posts','lock_questions','unlock_questions','pin_questions','unpin_questions')
    def has_add_permission(self,request):return False
    def get_fields(self,request,obj=None):
        return self.readonly_fields+ (('hidden',) if obj and obj.thread_id else ('hidden','locked','pinned'))
    @admin.action(permissions=['change'])
    def hide_posts(self,request,queryset):queryset.update(hidden=True)
    @admin.action(permissions=['change'])
    def show_posts(self,request,queryset):queryset.update(hidden=False)
    @admin.action(permissions=['change'])
    def lock_questions(self,request,queryset):queryset.filter(thread=None).update(locked=True)
    @admin.action(permissions=['change'])
    def unlock_questions(self,request,queryset):queryset.filter(thread=None).update(locked=False)
    @admin.action(permissions=['change'])
    def pin_questions(self,request,queryset):queryset.filter(thread=None).update(pinned=True)
    @admin.action(permissions=['change'])
    def unpin_questions(self,request,queryset):queryset.filter(thread=None).update(pinned=False)


@admin.register(DiscussionReport)
class ReportAdmin(admin.ModelAdmin):
    list_display=('post','reason','reporter','created','resolved')
    list_filter=('resolved',)
    readonly_fields=('post','reason','reporter','created','reported_text')
    actions=('resolve_reports',)
    def reported_text(self,obj):return obj.post.body
    def has_add_permission(self,request):return False
    @admin.action(permissions=['change'])
    def resolve_reports(self,request,queryset):queryset.update(resolved=True)

from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError
from .models import SupportPost, SecondFactor


class StudioAuthentication(AdminAuthenticationForm):
    def confirm_login_allowed(self,user):
        super().confirm_login_allowed(user)
        if SecondFactor.objects.filter(user=user).exclude(method='').exists():
            raise ValidationError('Use the Phys Notes home page to complete two-factor sign-in, then return to Studio.')


admin.site.login_form = StudioAuthentication


@admin.register(SupportPost)
class SupportAdmin(admin.ModelAdmin):
    list_display = ('__str__','author','status','official','hidden','updated')
    list_filter = ('status','hidden','official')
    readonly_fields = ('author','official','parent')
    search_fields = ('title','body')

    def save_model(self, request, obj, form, change):
        if not change:
            obj.author=request.user
            obj.official=True
        super().save_model(request,obj,form,change)
