from django.db import migrations, models
import django.db.models.deletion as deletion


class Migration(migrations.Migration):
    dependencies = [('shop', '0002_puzzle_use')]
    operations = [
        migrations.CreateModel(name='InventoryUse', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('kind', models.CharField(max_length=16, choices=[('double','Double points'),('joker','Joker'),('copy','Copieur'),('coal','Charbon'),('shield','Bouclier'),('mirror','Miroir'),('cleanse','Purificateur')])),
            ('message', models.CharField(max_length=200, blank=True)),
            ('used_at', models.DateTimeField(auto_now_add=True)),
            ('expires_at', models.DateTimeField(null=True, blank=True)),
            ('consumed_at', models.DateTimeField(null=True, blank=True)),
            ('outcome', models.CharField(max_length=32, blank=True)),
            ('purchase', models.OneToOneField(on_delete=deletion.PROTECT, related_name='inventory_use', to='shop.purchase')),
            ('participation', models.ForeignKey(on_delete=deletion.PROTECT, related_name='inventory_uses', to='games.playerseason')),
            ('target', models.ForeignKey(on_delete=deletion.PROTECT, related_name='targeted_uses', null=True, blank=True, to='games.playerseason')),
        ]),
        migrations.CreateModel(name='ScoreEffect', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('points', models.IntegerField()),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('use', models.OneToOneField(on_delete=deletion.PROTECT, to='shop.inventoryuse')),
            ('participation', models.ForeignKey(on_delete=deletion.PROTECT, to='games.playerseason')),
            ('restored_loss', models.OneToOneField(null=True, blank=True, on_delete=deletion.PROTECT, related_name='restoration', to='shop.scoreeffect')),
        ]),
    ]
