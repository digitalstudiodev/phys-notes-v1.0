from django.db import migrations, models
class Migration(migrations.Migration):
    initial=True
    dependencies=[migrations.swappable_dependency('auth.User')]
    operations=[migrations.CreateModel(name='Notebook',fields=[
        ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
        ('owner',models.OneToOneField(on_delete=models.CASCADE,to='auth.user')),
        ('records',models.JSONField(default=dict))])]
