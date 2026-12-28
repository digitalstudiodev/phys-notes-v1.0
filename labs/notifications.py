from django.db.models.signals import post_save,m2m_changed
from django.dispatch import receiver
from .accounts import notify
from .models import Enrollment,StudyEntry,StudentNote,Profile,Resume,Capstone,Contribution,Credential,Feedback

WORK={
    'python':('python','Python workbook','compute'),
    'experiment':('experiment','lab notebook','notebook'),
    'homework':('homework','practice problem set','homework'),
    'attempt':('other','quiz result','dashboard'),
    'response':('other','tutor response','dashboard'),
}


@receiver(post_save,sender=StudyEntry)
@receiver(post_save,sender=StudentNote)
@receiver(post_save,sender=Resume)
@receiver(post_save,sender=Enrollment)
@receiver(post_save,sender=Capstone)
@receiver(post_save,sender=Contribution)
@receiver(post_save,sender=Credential)
@receiver(post_save,sender=Feedback)
def created_item(sender,instance,created,raw,**kwargs):
    if not created or raw:return
    x=instance
    if sender==Enrollment:
        from .courses import CAT
        title=CAT.get(x.course,{}).get('title',x.course)
        notify(x.owner,'courses','Course enrollment confirmed','You enrolled in '+title+'.','courses/'+x.course)
        return
    if sender==Credential:
        notify(x.enrollment.owner,'other','New certificate','You earned '+x.award+'.','courses/'+x.enrollment.course+'/awards')
        return
    if sender==Capstone:
        notify(x.enrollment.owner,'other','Final project submitted','Your report is awaiting review.','courses/'+x.enrollment.course+'/awards')
        return
    if sender==Feedback:
        notify(x.author,'other','Feedback saved','Your résumé feedback was saved.','reviews')
        return
    if sender==Contribution:
        notify(x.owner,'other','Contribution shared','Your discussion post or observation has been shared.')
        return
    if sender==StudentNote:topic,label,route='notes','note','mynotes'
    elif sender==Resume:topic,label,route='other','résumé review','reviews'
    else:topic,label,route=WORK.get(x.kind,('other','workspace item','dashboard'))
    notify(x.owner,topic,'New '+label,'You created a '+label+' in Phys Notes.',route)


@receiver(m2m_changed,sender=Profile.following.through)
def followed(sender,instance,action,reverse,pk_set,**kwargs):
    if action!='post_add':return
    for other in Profile.objects.filter(pk__in=pk_set).select_related('user'):
        first,second=(other,instance) if reverse else (instance,other)
        notify(first.user,'following','Following confirmed','You are now following '+second.name+'.','people')
        notify(second.user,'followers','New follower',(first.name if first.public else 'A private member')+' started following you.','profile')
