import uuid
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from games.models import AdventCalendar, PlayerSeason
from scoring.models import ManualBonus
from scoring.queries import with_scores
from .models import ShopItem, Purchase
from .services import buy

class ShopTests(TestCase):
    def setUp(self):
        now = timezone.now()
        self.calendar = AdventCalendar.objects.create(year=2026,title='Noël',is_published=True,starts_at=now-timedelta(days=1),ends_at=now+timedelta(days=1))
        self.user = get_user_model().objects.create_user(email='shop@example.test',nickname='Shop')
        self.member = PlayerSeason.objects.create(calendar=self.calendar,user=self.user)
        ManualBonus.objects.create(participation=self.member,points=10,reason='Test',granted_by=self.user)
        call_command('seed_shop',2026)
        self.item = ShopItem.objects.get(calendar=self.calendar,kind='double')
        self.item.enabled=True
        self.item.save()
    def test_purchase_and_replay(self):
        token=uuid.uuid4()
        for _ in range(2):
            buy(user=self.user,year=2026,item_id=self.item.pk,token=token)
        self.assertEqual(Purchase.objects.count(),1)
        member=with_scores(PlayerSeason.objects.filter(pk=self.member.pk)).get()
        self.assertEqual((member.score,member.balance),(10,2))
        self.item.refresh_from_db()
        self.assertEqual(self.item.remaining,2)
        with self.assertRaises(ValidationError):
            buy(user=self.user,year=2026,item_id=self.item.pk,token=uuid.uuid4())
    def test_seed_preserves_price(self):
        self.item.price=9
        self.item.save()
        call_command('seed_shop',2026)
        self.item.refresh_from_db()
        self.assertEqual(self.item.price,9)
        self.assertEqual(ShopItem.objects.count(),7)
    def test_disabled_item(self):
        self.item.enabled=False
        self.item.save()
        with self.assertRaises(ValidationError):
            buy(user=self.user,year=2026,item_id=self.item.pk,token=uuid.uuid4())
