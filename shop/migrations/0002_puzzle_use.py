from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [('shop', '0001_initial'), ('scoring', '0004_correction_base_points')]
    operations = [migrations.CreateModel(name='PuzzleUse', fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('kind', models.CharField(max_length=16, choices=[('double','Double points'),('joker','Joker'),('copy','Copieur'),('coal','Charbon'),('shield','Bouclier'),('mirror','Miroir'),('cleanse','Purificateur')])),
        ('used_at', models.DateTimeField(auto_now_add=True)),
        ('purchase', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name='puzzle_use', to='shop.purchase')),
        ('day', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='games.adventday')),
        ('participation', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='games.playerseason')),
        ('copied_submission', models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.PROTECT, to='scoring.submission')),
    ], options={'constraints':[models.UniqueConstraint(fields=('participation','day','kind'), name='shop_one_puzzle_bonus_kind')]})]
