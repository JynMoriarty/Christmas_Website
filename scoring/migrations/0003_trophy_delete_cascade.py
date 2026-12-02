from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("scoring", "0002_trophies")]
    operations = [
        migrations.AlterField(
            model_name="trophyaward",
            name="trophy",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="awards", to="scoring.trophy"),
        ),
    ]
