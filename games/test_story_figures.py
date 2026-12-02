import re
from datetime import timedelta
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.template import Context, Template
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import AdventCalendar, AdventDay, PlayerSeason, StoryFigureVisibility
from .story_figures import FIGURES


SVG = {"s": "http://www.w3.org/2000/svg"}
STANDALONE = re.compile(r'<svg xmlns="http://www.w3.org/2000/svg" class="scene-figure"\s.*?</svg>', re.S)
EXPECTED = {
    "archives": "L", "chimney": "T", "dormer": "O", "fir": "N", "garland": "R", "gifts": "K",
    "login": "A", "puzzle": "J", "ranking": "N", "register": "T", "shop": "U", "terms": "I", "trophies": "O",
}


class FigureArtworkTests(SimpleTestCase):
    def test_original_vector_artwork_and_letters(self):
        self.assertEqual({key: figure.letter for key, figure in FIGURES.items()}, EXPECTED)
        self.assertEqual({figure.artwork for figure in FIGURES.values()}, {f"elf_{n:02d}.svg" for n in range(1, 14)})
        self.assertEqual(len({figure.period for figure in FIGURES.values()}), 13)
        drawing = Template('{% load story_figures %}{% story_figure key %}')
        shapes = set()
        identifiers = set()
        for key, letter in EXPECTED.items():
            with self.subTest(figure=key):
                svg = drawing.render(Context({"key": key}))
                root = ElementTree.fromstring(svg)
                self.assertEqual(root.get("aria-label"), f"Lettre {letter}")
                self.assertEqual(root.findtext('s:title', namespaces=SVG), f"Lettre {letter}")
                self.assertEqual([node.text for node in root.findall('.//s:text[@class="scene-letter"]', SVG)], [letter])
                paths = frozenset(node.get("d") for node in root.findall('.//s:path', SVG))
                self.assertGreater(len(paths), 10)
                self.assertNotIn(paths, shapes)
                shapes.add(paths)
                self.assertTrue(any("scene-motion" in node.get("class", "").split() for node in root.iter()))
                self.assertFalse(any(root.findall(f'.//s:{tag}', SVG) for tag in ("image", "script", "foreignObject")))

                local_ids = [node.get("id") for node in root.iter() if node.get("id")]
                self.assertTrue(local_ids)
                self.assertEqual(len(local_ids), len(set(local_ids)))
                self.assertFalse(identifiers.intersection(local_ids))
                identifiers.update(local_ids)
                refs = set(re.findall(r"url\(#([^)]+)\)", svg))
                self.assertTrue(refs)
                self.assertEqual(refs - set(local_ids), set())


class FigurePlacementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.player = users.objects.create_user(email="joueur@example.test", nickname="Joueur")
        cls.staff = users.objects.create_user(email="atelier@example.test", nickname="Atelier", is_staff=True)
        cls.staff.user_permissions.add(Permission.objects.get(codename="view_storyfigurevisibility"))
        cls.inactive = users.objects.create_user(
            email="inactive@example.test", nickname="Inactif", is_staff=True, is_active=False,
        )
        now = timezone.now()
        cls.calendar = AdventCalendar.objects.create(
            year=2026, title="Noël à l’atelier", is_published=True,
            starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=2),
        )
        PlayerSeason.objects.create(user=cls.player, calendar=cls.calendar)
        for number in (1, 2):
            AdventDay.objects.create(
                calendar=cls.calendar, day_number=number, title=f"Énigme {number}",
                description="Une consigne de test", is_published=True,
                starts_at=now - timedelta(hours=1), ends_at=now + timedelta(hours=12),
            )

    def test_staff_gallery_is_private_and_read_only(self):
        url = reverse("games:artwork_studio_figures")
        self.assertEqual(self.client.get(url).status_code, 302)
        for user in (self.player, self.inactive):
            with self.subTest(user=user.nickname):
                self.client.force_login(user)
                self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.staff)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(len(STANDALONE.findall(response.content.decode())), 13)
        self.assertEqual(self.client.post(url).status_code, 405)
        self.assertContains(self.client.get(reverse("games:artwork_studio")), f'href="{url}"')

    def test_house_contains_the_decorations_in_both_collections(self):
        self.client.force_login(self.staff)
        url = reverse("games:artwork_studio_house")
        for collection in ("stable", "artistic"):
            with self.subTest(collection=collection):
                html = self.client.get(url, {"artwork": collection, "seed": 42}).content.decode()
                start = html.index('<svg xmlns="http://www.w3.org/2000/svg" class="house-scenery"')
                scene = ElementTree.fromstring(html[start:html.index("</svg>", start) + len("</svg>")])
                groups = scene.findall('.//s:g[@class="scene-figure"]', SVG)
                self.assertEqual(scene.get("role"), "group")
                self.assertCountEqual([group.get("aria-label") for group in groups], ["Lettre T", "Lettre O", "Lettre N", "Lettre K", "Lettre R"])
                for group in groups:
                    self.assertEqual(group.findtext('.//s:text[@class="scene-letter"]', namespaces=SVG), group.get("aria-label")[-1:])

    def test_public_and_player_pages_show_only_their_own_figure(self):
        calendar_url = reverse("games:player_calendar", args=[self.calendar.year])
        self.client.force_login(self.player)
        self.assertNotContains(self.client.get(calendar_url), 'class="scene-figure"')
        self.client.logout()
        StoryFigureVisibility.objects.create(calendar=self.calendar, mode=StoryFigureVisibility.Mode.VISIBLE)
        public = {"login": "A", "register": "T", "terms": "I"}
        for route, letter in public.items():
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertContains(response, f'aria-label="Lettre {letter}"', count=1)
                self.assertContains(response, 'class="auth-motion-toggle"', count=1)
                self.assertEqual(len(STANDALONE.findall(response.content.decode())), 1)

        self.client.force_login(self.player)
        year = self.calendar.year
        pages = {
            reverse("games:leaderboard", args=[year]): "N",
            reverse("shop:catalog", args=[year]): "U",
            reverse("games:trophy_gallery", args=[year]): "O",
            reverse("archives"): "L",
            reverse("games:day_detail", args=[year, 1]): "J",
            reverse("games:day_detail", args=[year, 2]): "J",
        }
        puzzles = []
        gallery_url = reverse("games:artwork_studio_figures")
        for url, letter in pages.items():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, f'aria-label="Lettre {letter}"', count=1)
                self.assertContains(response, 'class="site-motion-toggle"', count=1)
                self.assertNotContains(response, gallery_url)
                figures = STANDALONE.findall(response.content.decode())
                self.assertEqual(len(figures), 1)
                if letter == "J":
                    puzzles.append(figures[0])
        self.assertEqual(puzzles[0], puzzles[1])
        self.assertContains(self.client.get(calendar_url), 'class="scene-figure"', count=5)
