from django.utils.html import format_html
from django.contrib import admin,messages
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.cache import never_cache
from django.shortcuts import render
from .models import Lesson,Note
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
    context={**admin.site.each_context(request),'title':'Overview','lessons':Lesson.objects.count(),'notes':Note.objects.count(),
        'recent':Note.objects.order_by('-updated')[:4]}
    return render(request,'admin/studio.html',context)

@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    change_form_template="admin/editor.html"
    list_display=('title','course','visibility','linked','updated')
    list_filter=('public','course','lessons')
    search_fields=('title','body','course')
    filter_horizontal=('lessons',)
    fieldsets=[('Note',{'fields':('title','course','body','url')}),
               ('Related physics material',{'fields':('lessons',),'description':'Choose any number of labs. Links appear in both directions.'}),
               ('Visibility',{'fields':('public',)})]
    def get_queryset(self,request):
        qs=super().get_queryset(request).prefetch_related('lessons')
        return qs if request.user.is_superuser else qs.filter(public=True)
    def has_change_permission(self,request,obj=None):return request.user.is_superuser
    has_add_permission=has_change_permission
    has_delete_permission=has_change_permission
    def linked(self,obj):return ', '.join(str(x) for x in obj.lessons.all()) or '—'
    def visibility(self,obj):
        return format_html('<span class="pill {}">{}</span>','paid' if obj.public else 'private','Public' if obj.public else 'Private')

class MaterialForm(forms.ModelForm):
    simulation=forms.ChoiceField(choices=[('', 'Custom graph')]+[(l['id'],l['title']) for l in json.loads((settings.BASE/'lessons.json').read_text())['labs']],required=False)
    class Meta:
        model=Lesson
        fields='__all__'
    def clean(self):
        d=super().clean()
        if not d.get('formula') and not d.get('simulation'):raise forms.ValidationError('Select a simulation or supply a formula.')
        if d.get('slug') in ('features','report','calculators','profile','people','mentors','mynotes','start','board','jobs','reviews','dashboard','homework','math','notebook','compute','research','map','formulas','careers','college','isle','about','creator','articles','saved','books','studio-preview'):raise forms.ValidationError('This address is reserved.')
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

