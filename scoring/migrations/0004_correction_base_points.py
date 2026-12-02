from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [('scoring', '0003_trophy_delete_cascade')]
    operations = [migrations.AddField(model_name='answercorrection', name='base_points', field=models.PositiveIntegerField(null=True, blank=True, verbose_name='Points de base')), migrations.AlterField(model_name='answercorrection', name='points', field=models.PositiveIntegerField(verbose_name='Points finaux'))]
