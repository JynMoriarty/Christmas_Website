from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import F
from games.models import AdventCalendar
from shop.models import ShopItem

class Command(BaseCommand):
    help = 'Initialise les sept articles sans écraser les réglages existants.'
    def add_arguments(self, parser):
        parser.add_argument('year', type=int)
    @transaction.atomic
    def handle(self, *args, **options):
        qs = AdventCalendar.objects.filter(year=options['year'],is_finalized=False)
        if not qs.update(year=F('year')):
            raise CommandError('Édition inexistante ou clôturée.')
        calendar = qs.get()
        for kind, price, initial, total, limit in [('double',8,3,9,3),('joker',5,3,9,2),('copy',8,2,4,1),('coal',5,3,9,3),('shield',3,4,12,3),('mirror',6,2,4,1),('cleanse',6,2,4,1)]:
            ShopItem.objects.get_or_create(calendar=calendar,kind=kind,defaults=dict(price=price,released_stock=initial,total_stock=total,player_limit=limit))
        self.stdout.write(self.style.SUCCESS('Catalogue initialisé (articles désactivés par défaut).'))
