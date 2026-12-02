import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('scoring', '0001_initial'),
        ('games', '0004_alter_adventday_options_adventday_is_neutralized'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name='Trophy',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100)),
                ('description', models.TextField()),
                ('points', models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ('single_winner', models.BooleanField(default=False)),
                ('is_secret', models.BooleanField(default=False)),
                ('is_published', models.BooleanField(default=False)),
                ('is_active', models.BooleanField(default=True)),
                ('starts_at', models.DateTimeField(blank=True, null=True)),
                ('ends_at', models.DateTimeField(blank=True, null=True)),
                ('position', models.PositiveIntegerField(default=0)),
                ('illustration', models.SlugField(blank=True, max_length=50)),
                ('calendar', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='trophies', to='games.adventcalendar')),
            ],
            options={'ordering': ['position', 'pk'], 'verbose_name': 'Trophée', 'verbose_name_plural': 'Trophées', 'constraints': [
                models.UniqueConstraint(fields=('calendar', 'name'), name='unique_trophy_name_per_calendar'),
                models.CheckConstraint(condition=models.Q(points__gt=0), name='trophy_points_positive'),
                models.CheckConstraint(condition=models.Q(starts_at__isnull=True) | models.Q(ends_at__isnull=True) | models.Q(starts_at__lt=models.F('ends_at')), name='trophy_dates_ordered'),
            ]},
        ),
        migrations.CreateModel(
            name='TrophyAward',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('points', models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ('granted_at', models.DateTimeField(auto_now_add=True)),
                ('revoked_at', models.DateTimeField(blank=True, null=True)),
                ('revocation_reason', models.CharField(blank=True, max_length=250)),
                ('single_winner', models.BooleanField(default=False)),
                ('trophy', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='awards', to='scoring.trophy')),
                ('participation', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='trophy_awards', to='games.playerseason')),
                ('submission', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='trophy_awards', to='scoring.submission')),
                ('granted_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='trophy_awards_granted', to=settings.AUTH_USER_MODEL)),
                ('revoked_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='trophy_awards_revoked', to=settings.AUTH_USER_MODEL)),
            ],
            options={'ordering': ['-granted_at', '-pk'], 'verbose_name': 'Attribution de trophée', 'verbose_name_plural': 'Attributions de trophées', 'constraints': [
                models.CheckConstraint(condition=models.Q(points__gt=0), name='trophy_award_points_positive'),
                models.UniqueConstraint(fields=('trophy', 'participation'), condition=models.Q(revoked_at__isnull=True), name='unique_active_trophy_per_player'),
                models.UniqueConstraint(fields=('trophy',), condition=models.Q(revoked_at__isnull=True, single_winner=True), name='unique_active_single_winner'),
                models.CheckConstraint(condition=models.Q(revoked_at__isnull=True, revoked_by__isnull=True) | models.Q(revoked_at__isnull=False, revoked_by__isnull=False), name='trophy_revocation_pair'),
            ]},
        ),
    ]
