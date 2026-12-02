from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from games.models import AdventCalendar
from scoring.models import Trophy


TROPHIES = (
    ('Sherlock Holmes', 'Obtenir 17 bonnes réponses consécutives.', 5, False, False, 'sherlock-holmes'),
    ('The Flash', 'Être le premier à répondre correctement à au moins une énigme.', 3, False, False, 'the-flash'),
    ('Précoce', 'Être le premier à répondre à la première énigme jouable, correctement ou non.', 5, True, False, 'precoce'),
    ('The Ender', 'Être le dernier à répondre à la dernière énigme jouable, correctement ou non.', 5, True, False, 'the-ender'),
    ('Ducobu', 'Cumuler le plus de mauvaises réponses, hors absences de réponse.', 5, True, False, 'ducobu'),
    ('Crésus', 'Avoir dépensé le plus de points dans la boutique.', 4, True, False, 'cresus'),
    ('Le fan', 'Avoir répondu à toutes les énigmes jouables, correctement ou non.', 5, False, False, 'le-fan'),
    ('James Bond', 'Découvrir le secret des CGU et transmettre la phrase à l’organisateur.', 10, False, True, 'james-bond'),
    ('La Menace', 'Remporter le plus de trophées, hors La Menace elle-même. Les ex æquo sont récompensés.', 10, False, False, 'la-menace'),
)


class Command(BaseCommand):
    help = 'Crée les neuf trophées 2026 sans modifier les trophées existants.'

    @transaction.atomic
    def handle(self, *args, **options):
        calendar = AdventCalendar.objects.select_for_update().filter(year=2026).first()
        if calendar is None or calendar.is_finalized:
            raise CommandError('Créer une édition 2026 non finalisée avant cette commande.')
        created = 0
        for position, (name, description, points, unique, secret, illustration) in enumerate(TROPHIES, 1):
            _, new = Trophy.objects.get_or_create(calendar=calendar, name=name, defaults={
                'description': description, 'points': points, 'single_winner': unique,
                'is_secret': secret, 'illustration': illustration, 'position': position,
                'is_published': True, 'is_active': illustration != 'cresus',
            })
            created += int(new)
        self.stdout.write(self.style.SUCCESS(f'{created} trophée(s) créé(s), {len(TROPHIES)-created} conservé(s).'))
