from datetime import timedelta
from pathlib import Path
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from shop.models import ShopItem

from .models import AdventCalendar, PlayerSeason


class SiteMotionResourcesTests(TestCase):
    def test_public_pages_share_the_motion_control(self):
        for route in ("login", "register", "terms"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertContains(response, "js/site-motion.js", count=1)
                self.assertContains(response, 'class="auth-motion-toggle"', count=1)
                self.assertContains(response, "Suspendre les animations")

    def test_shop_illustrations_are_static_in_an_image_element(self):
        for kind in ShopItem.Kind.values:
            with self.subTest(kind=kind):
                path = finders.find(f"images/shop/{kind}.svg")
                self.assertIsNotNone(path)
                source = Path(path).read_bytes()
                root = ElementTree.fromstring(source)
                self.assertGreater(len(list(root.iter())), 30)
                self.assertNotIn(b"animation", source)
                self.assertNotIn(b"<animate", source)


class CalendarMotionResourcesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            email="animation@example.test", nickname="Animation", is_staff=True,
        )
        now = timezone.now()
        cls.calendar = AdventCalendar.objects.create(
            year=2026, title="Calendrier de test", is_published=True,
            starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1),
        )
        PlayerSeason.objects.create(user=cls.staff, calendar=cls.calendar)

    def setUp(self):
        self.client.force_login(self.staff)

    def test_opening_template_loads_once_in_the_player_calendar(self):
        response = self.client.get(reverse("games:player_calendar", args=[self.calendar.year]))
        self.assertContains(response, "js/site-motion.js", count=1)
        self.assertContains(response, "js/calendar-opening.js", count=1)
        self.assertContains(response, '<template id="calendar-opening">', count=1)
        self.assertContains(response, "Passer l’animation")
        self.assertLess(
            response.content.index(b"js/site-motion.js"), response.content.index(b"js/calendar-opening.js"),
        )

    def test_artistic_house_uses_the_shared_control_without_player_opening(self):
        response = self.client.get(reverse("games:artwork_studio_house"), {"artwork": "artistic"})
        self.assertContains(response, "js/site-motion.js", count=1)
        self.assertContains(response, 'class="site-motion-toggle"', count=1)
        self.assertContains(response, 'class="studio-new-svg"', count=24)
        self.assertNotContains(response, "js/calendar-opening.js")
        self.assertNotContains(response, 'id="calendar-opening"')
