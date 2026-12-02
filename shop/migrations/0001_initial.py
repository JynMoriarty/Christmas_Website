import django.core.validators
import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = [('games','0004_alter_adventday_options_adventday_is_neutralized')]
    operations = [
        migrations.CreateModel(name='ShopItem', fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('kind',models.CharField(max_length=16,choices=[('double','Double points'),('joker','Joker'),('copy','Copieur'),('coal','Charbon'),('shield','Bouclier'),('mirror','Miroir'),('cleanse','Purificateur')])),
            ('price',models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
            ('released_stock',models.PositiveIntegerField(default=0,verbose_name='Stock mis en vente (cumulé)')),
            ('total_stock',models.PositiveIntegerField(verbose_name='Plafond de stock édition')),
            ('sold',models.PositiveIntegerField(default=0,editable=False)),
            ('player_limit',models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
            ('enabled',models.BooleanField(default=False)),
            ('protection_hours',models.PositiveIntegerField(default=24,validators=[django.core.validators.MinValueValidator(1)])),
            ('calendar',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='games.adventcalendar')),
        ],options={'verbose_name':'Article de boutique','verbose_name_plural':'Articles de boutique','constraints':[models.UniqueConstraint(fields=('calendar','kind'),name='shop_unique_kind'),models.CheckConstraint(condition=models.Q(sold__lte=models.F('released_stock'),released_stock__lte=models.F('total_stock'),price__gt=0,player_limit__gt=0,protection_hours__gt=0),name='shop_valid_stock')]}),
        migrations.CreateModel(name='Purchase',fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('price',models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
            ('purchased_at',models.DateTimeField(auto_now_add=True)),
            ('token',models.UUIDField(unique=True,editable=False)),
            ('item',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='shop.shopitem')),
            ('participation',models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,to='games.playerseason')),
        ],options={'verbose_name':'Achat','verbose_name_plural':'Achats et inventaires','constraints':[models.CheckConstraint(condition=models.Q(price__gt=0),name='shop_purchase_positive')]}),
    ]
