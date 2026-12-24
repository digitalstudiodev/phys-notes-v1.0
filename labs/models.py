from django.db import models
class Notebook(models.Model):
    owner = models.OneToOneField('auth.User', on_delete=models.CASCADE)
    records = models.JSONField(default=dict)

class Lesson(models.Model):
    equation=models.CharField(max_length=280,blank=True)
    derivation=models.TextField(blank=True)
    excerpt=models.TextField(blank=True)
    citation=models.CharField(max_length=400,blank=True)
    textbook_url=models.URLField(blank=True,max_length=1200)
    problem=models.TextField(blank=True)
    solution=models.FloatField(null=True,blank=True)
    reasoning=models.TextField(blank=True)
    transfer=models.TextField(blank=True)
    transfer_answer=models.FloatField(null=True,blank=True)
    simulation=models.SlugField(blank=True)
    observation=models.TextField(blank=True,help_text='Optional replacement for the three-setting observation instructions.')
    prediction=models.TextField(blank=True,help_text='Optional replacement for the competing-explanations prompt.')
    second_quiz=models.CharField(blank=True,max_length=500,help_text='Leave blank for a numerical question or enter Question | Correct answer | Alternative | Alternative.')
    introduction=models.TextField(blank=True)
    worked_example=models.TextField(blank=True)
    test_prompt=models.TextField(blank=True)
    source_name=models.CharField(max_length=400,blank=True)
    source_url=models.URLField(blank=True,max_length=1200)
    formula=models.CharField(max_length=250,blank=True,help_text='Optional custom graph in x. Examples: 2*x**2, sin(x), exp(-x).')
    x_label=models.CharField(max_length=80,blank=True)
    y_label=models.CharField(max_length=80,blank=True)
    lower=models.FloatField(null=True,blank=True)
    upper=models.FloatField(null=True,blank=True)
    initial=models.FloatField(null=True,blank=True)
    slug=models.SlugField(primary_key=True)
    title=models.CharField(max_length=120)
    field=models.CharField('Subject',max_length=80)
    level=models.CharField(max_length=32,choices=[(x,x) for x in ('Undergraduate','Advanced undergraduate','Graduate')])
    question=models.TextField('Opening question')
    law=models.TextField('Model and explanation')
    challenge=models.TextField('Application exercise')
    prompt=models.CharField('Quiz question',max_length=300)
    correct=models.CharField(max_length=200)
    alternative_one=models.CharField(max_length=200)
    alternative_two=models.CharField(max_length=200)
    reading=models.TextField('Guided reading',blank=True)
    reference_one=models.URLField(blank=True)
    reference_two=models.URLField(blank=True)
    position=models.PositiveIntegerField(default=0)
    class Meta:
        ordering=['position','title']
        verbose_name='physics lesson'
    def clean(self):
        from django.core.exceptions import ValidationError
        if self.formula:
            from .expressions import compile_formula
            compile_formula(self)
        if self.source_url and not self.source_url.startswith('https://'):raise ValidationError('Use HTTPS for the lesson source.')
        if self.textbook_url and not self.textbook_url.startswith('https://'):raise ValidationError('Textbook links must use HTTPS.')
        if self.excerpt and not (self.citation and self.textbook_url):raise ValidationError('Credit the excerpt with a source title and link.')
        if bool(self.problem)!=(self.solution is not None) or bool(self.transfer)!=(self.transfer_answer is not None):raise ValidationError('Each numerical exercise needs a prompt and a numeric answer.')
        if self.second_quiz:
            parts=[p.strip() for p in self.second_quiz.split('|')]
            if len(parts)!=4 or not all(parts) or len(set(parts[1:]))!=3:raise ValidationError('Enter one question and three distinct answers separated by |.')
        answers=[self.correct,self.alternative_one,self.alternative_two]
        if len(set(answers))!=3 or any('|' in x for x in [self.prompt]+answers):
            raise ValidationError('Enter three distinct answers and avoid the | character.')
        for u in (self.reference_one,self.reference_two):
            if u and not u.startswith(('https://','http://')):
                raise ValidationError('Reference links must use HTTP or HTTPS.')
    def __str__(self):return self.title

class Note(models.Model):
    title=models.CharField(max_length=240)
    course=models.CharField(max_length=140)
    body=models.TextField(blank=True)
    url=models.URLField('Original source',blank=True,max_length=1024)
    public=models.BooleanField('Publish to everyone',default=False,help_text='Unchecked notes and their source URLs are visible only to superusers.')
    lessons=models.ManyToManyField(Lesson,blank=True,related_name='notes')
    updated=models.DateTimeField(auto_now=True)
    class Meta:
        ordering=['course','title']
        verbose_name='college note'
    def clean(self):
        from django.core.exceptions import ValidationError
        if not (self.body or self.url):
            raise ValidationError('Add note text or a source link.')
        if self.url and not self.url.startswith(('http://','https://')):
            raise ValidationError('Use an HTTP or HTTPS source.')
    def __str__(self):return self.title

class Book(models.Model):
    title=models.CharField(max_length=160)
    author=models.CharField(max_length=150)
    level=models.CharField(max_length=25,choices=[(x,x) for x in ('Undergraduate','Graduate')])
    subject=models.CharField(max_length=80)
    description=models.TextField()
    link=models.URLField(max_length=1500)
    affiliate=models.URLField(blank=True,max_length=1500,help_text='Optional full HTTPS affiliate link with your tracking ID.')
    lesson=models.ForeignKey(Lesson,blank=True,null=True,on_delete=models.SET_NULL)
    def clean(self):
        from django.core.exceptions import ValidationError
        if any(u and not u.startswith('https://') for u in (self.affiliate,self.link)):raise ValidationError('Use HTTPS links.')
    def __str__(self):return self.title

class MarketSnapshot(models.Model):
    source=models.CharField(max_length=70)
    day=models.DateField()
    captured=models.DateTimeField()
    payload=models.JSONField()
    class Meta:
        constraints=[models.UniqueConstraint(fields=['source','day'],name='one_daily_snapshot')]
        ordering=['-captured']

class NoteBookmark(models.Model):
    owner=models.ForeignKey('auth.User',on_delete=models.CASCADE)
    note=models.ForeignKey(Note,on_delete=models.CASCADE)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['owner','note'],name='one_note_bookmark')]


class StudyEntry(models.Model):
    owner = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    kind = models.CharField(max_length=16)
    title = models.CharField(max_length=160)
    lab = models.CharField(max_length=50, blank=True)
    data = models.JSONField(default=dict)
    updated = models.DateTimeField(auto_now=True)


class HomeworkPDF(models.Model):
    entry = models.OneToOneField(StudyEntry, on_delete=models.CASCADE)
    content = models.BinaryField()


class Resume(models.Model):
    owner = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    title = models.CharField(max_length=140)
    content = models.BinaryField()
    community = models.BooleanField(default=False)
    closed = models.BooleanField(default=False)
    invited = models.ManyToManyField('auth.User', related_name='review_invitations')
    comment_count = models.PositiveSmallIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(comment_count__lte=10),name='resume_limit')]


class Feedback(models.Model):
    resume = models.ForeignKey(Resume,on_delete=models.CASCADE)
    author = models.ForeignKey('auth.User',on_delete=models.SET_NULL,null=True)
    body = models.TextField(max_length=3000)
    created = models.DateTimeField(auto_now_add=True)


class Profile(models.Model):
    user = models.OneToOneField('auth.User', on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    details = models.JSONField(default=dict)
    public = models.BooleanField(default=False)
    mentor = models.BooleanField(default=False)
    seeking = models.BooleanField(default=False)
    following = models.ManyToManyField('self', symmetrical=False, related_name='followers')


class Mentorship(models.Model):
    mentor = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='requests_in')
    student = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='requests_out')
    goal = models.CharField(max_length=500)
    accepted = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['mentor','student'], name='unique_mentor_request')]


class Publication(models.Model):
    pdf = models.BinaryField(null=True)
    entry = models.OneToOneField(StudyEntry, on_delete=models.CASCADE)
    title = models.CharField(max_length=160)
    body = models.JSONField(default=dict)
    updated = models.DateTimeField(auto_now=True)


class StudentNote(models.Model):
    library=models.BooleanField(default=False)
    resources=models.JSONField(default=list)
    published = models.BooleanField(default=False)
    owner = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    title = models.CharField(max_length=160)
    course = models.CharField(max_length=100)
    latex = models.TextField(blank=True)
    extension = models.CharField(max_length=4,blank=True)
    content = models.BinaryField(blank=True)
    updated = models.DateTimeField(auto_now=True)
