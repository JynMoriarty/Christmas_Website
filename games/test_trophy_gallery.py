from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from games.models import AdventCalendar, PlayerSeason
from scoring.models import Trophy, TrophyAward


class TrophyGalleryTests(TestCase):
    def setUp(self):
        now = timezone.now()
        self.calendar = AdventCalendar.objects.create(year=2026, title='Noël', is_published=True,
            starts_at=now-timedelta(days=1), ends_at=now+timedelta(days=1))
        self.user = get_user_model().objects.create_user(email='player@example.test', nickname='Joueur')
        self.other = get_user_model().objects.create_user(email='other@example.test', nickname='Autre')
        self.member = PlayerSeason.objects.create(calendar=self.calendar, user=self.user)
        self.url = reverse('games:trophy_gallery', args=[2026])
        self.client.force_login(self.user)

    def test_seed_preserves_existing_and_creates_nine(self):
        call_command('seed_trophies_2026', stdout=StringIO())
        trophy = Trophy.objects.get(calendar=self.calendar, name='Sherlock Holmes')
        trophy.points = 7
        trophy.save()
        call_command('seed_trophies_2026', stdout=StringIO())
        self.assertEqual(self.calendar.trophies.count(), 9)
        trophy.refresh_from_db()
        self.assertEqual(trophy.points, 7)
        self.assertFalse(self.calendar.trophies.get(name='Crésus').is_active)
        response = self.client.get(self.url)
        self.assertContains(response, 'James Bond')
        self.assertNotContains(response, 'transmettre la phrase')
        self.assertEqual(response.context['trophy_count'], 9)

    def test_access_and_private_description(self):
        Trophy.objects.create(calendar=self.calendar, name='Secret', description='PRIVATE-CONDITION', points=5, is_secret=True, is_published=True)
        Trophy.objects.create(calendar=self.calendar, name='PRIVATE-DRAFT', description='Draft', points=1)
        response = self.client.get(self.url)
        self.assertContains(response, 'Secret')
        self.assertNotContains(response, 'PRIVATE-CONDITION')
        self.assertNotContains(response, 'PRIVATE-DRAFT')
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_award_snapshot_and_revocation(self):
        trophy = Trophy.objects.create(calendar=self.calendar, name='Test', description='Condition', points=5, is_published=True)
        award = TrophyAward.objects.create(trophy=trophy, participation=self.member, points=5, granted_by=self.other)
        trophy.points = 9
        trophy.save()
        response = self.client.get(self.url)
        self.assertEqual(response.context['earned_points'], 5)
        self.assertEqual(response.context['entries'][0]['points'], 5)
        self.assertEqual(response.context['earned_count'], 1)
        award.revoked_at = timezone.now()
        award.revoked_by = self.other
        award.revocation_reason = 'Test'
        award.save()
        response = self.client.get(self.url)
        self.assertEqual(response.context['earned_count'], 0)
        self.assertEqual(response.context['earned_points'], 0)
