from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('shop', '0003_inventory_effects')]
    operations = [migrations.AddField(model_name='inventoryuse', name='acknowledged_at', field=models.DateTimeField(null=True, blank=True))]
