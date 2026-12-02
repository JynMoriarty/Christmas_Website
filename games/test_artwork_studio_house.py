import re
from collections import Counter
from html.parser import HTMLParser
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from .design.generator import generate_calendar_design
from .layout import generate_calendar_layout


class HouseMarkup(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.ids = Counter()
        self.svg_references = set()
        self.cells = {}
        self.face_count = 0
        self.feed(html)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        classes = attrs.get("class", "").split()
        if "id" in attrs:
            self.ids[attrs["id"]] += 1
        if tag == "use" and attrs.get("href", "").startswith("#"):
            self.svg_references.add(attrs["href"][1:])
        for _, value in attributes:
            self.svg_references.update(re.findall(r"url\(#([^)]+)\)", value or ""))
        if "calendar-cell" in classes:
            self.cells[int(attrs["data-day"])] = attrs
        if "cell-face-svg" in classes:
            self.face_count += 1


class StudioHouseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.staff = user_model.objects.create_user(
            email="house-staff@example.invalid", nickname="Maison staff", is_staff=True
        )
        cls.staff.user_permissions.add(Permission.objects.get(codename="view_storyfigurevisibility"))
        cls.player = user_model.objects.create_user(
            email="house-player@example.invalid", nickname="Maison joueur"
        )

    def setUp(self):
        self.url = reverse("games:artwork_studio_house")

    def test_staff_only_and_read_only(self):
        login = f"{reverse('admin:login')}?next={self.url}"
        self.assertRedirects(self.client.get(self.url), login, fetch_redirect_response=False)
        self.client.force_login(self.player)
        self.assertRedirects(self.client.get(self.url), login, fetch_redirect_response=False)

        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.client.head(self.url).status_code, 200)
        self.assertEqual(self.client.post(self.url).status_code, 405)

    def test_gallery_links_to_house_and_keeps_selected_format(self):
        self.client.force_login(self.staff)
        gallery_url = reverse("games:artwork_studio")
        response = self.client.get(gallery_url, {"format": "panoramic"})
        self.assertEqual(response.context["selected"], "panoramic")
        self.assertContains(response, 'data-studio-theme=', count=24)
        self.assertContains(response, f'href="{self.url}"')
        self.assertContains(self.client.get(self.url), f'href="{gallery_url}"')

    def test_house_renders_the_stable_geometry_and_faces_for_each_seed(self):
        self.client.force_login(self.staff)
        for seed in (2026, 42, 12345, 2412, 0, 2**32 - 1):
            with self.subTest(seed=seed):
                response = self.client.get(self.url, {"seed": seed})
                expected = generate_calendar_design(generate_calendar_layout(seed=seed))["cells"]
                self.assertEqual(response.context["seed"], seed)
                self.assertEqual(response.context["cells"], expected)
                self.assertTemplateUsed(response, "games/components/cell_face.html")
                self.assertNotContains(response, "advent-frame")
                self.assertNotContains(response, "studio-new-svg")

                markup = HouseMarkup(response.content.decode())
                self.assertEqual(set(markup.cells), set(range(1, 25)))
                self.assertEqual(markup.face_count, 24)
                for cell in expected:
                    rendered = markup.cells[cell["day_number"]]
                    self.assertEqual(rendered["data-theme"], cell["theme"])
                    for edge, value in cell["geometry"]["position"].items():
                        self.assertIn(f"--cell-{edge}: {value}%;", rendered["style"])

    def test_invalid_seeds_fall_back_to_the_default(self):
        self.client.force_login(self.staff)
        for seed in ("", "sapin", "-1", str(2**32)):
            with self.subTest(seed=seed):
                response = self.client.get(self.url, {"seed": seed})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["seed"], 2026)

    def test_svg_references_are_unique_and_elf_slots_are_present(self):
        self.client.force_login(self.staff)
        html = self.client.get(self.url, {"seed": 42}).content.decode()
        markup = HouseMarkup(html)
        self.assertFalse([identifier for identifier, count in markup.ids.items() if count > 1])
        self.assertTrue(markup.svg_references)
        self.assertEqual(markup.svg_references - markup.ids.keys(), set())

        start = html.index('<svg xmlns="http://www.w3.org/2000/svg" class="house-scenery"')
        scenery = ElementTree.fromstring(html[start:html.index("</svg>", start) + len("</svg>")])
        self.assertEqual(scenery.attrib["viewBox"], "0 0 1560 1260")
        self.assertEqual(
            {node.get("data-elf-slot") for node in scenery.iter() if "data-elf-slot" in node.attrib},
            {"dormer", "chimney", "fir", "foundation", "pilaster"},
        )

    def test_landscape_has_separate_valid_vector_layers(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertTemplateUsed(response, "games/studio_house/sky.html")
        self.assertTemplateUsed(response, "games/studio_house/landscape.html")
        self.assertContains(response, 'id="studio-sky-moon"', count=1)
        self.assertContains(response, 'class="house-motion house-smoke-wisp"', count=6)
        for layer in ("far", "middle", "near"):
            self.assertContains(response, f'house-snow-layer--{layer}', count=1)

        html = response.content.decode()
        for css_class, expected_ids in (
            ("house-sky", {"studio-sky-small-stars", "studio-sky-bright-star"}),
            ("house-moon", {"studio-sky-moon", "studio-sky-moon-halo"}),
            ("house-landscape", {"studio-land-ridges", "studio-land-treeline", "studio-land-foreground"}),
        ):
            with self.subTest(layer=css_class):
                start = html.index(f'<svg xmlns="http://www.w3.org/2000/svg" class="{css_class}"')
                end = html.index("</svg>", start) + len("</svg>")
                layer = ElementTree.fromstring(html[start:end])
                self.assertTrue(expected_ids <= {node.get("id") for node in layer.iter()})

    def test_landscape_animations_load_only_in_the_house_preview(self):
        self.client.force_login(self.staff)
        response = self.client.get(self.url)
        self.assertContains(response, 'class="site-motion-toggle"', count=1)
        resources = ("css/artwork-studio-house-motion.css", "js/artwork-studio-house.js")
        for resource in resources:
            self.assertContains(response, resource, count=1)

        for route in ("games:artwork_studio", "games:calendar_preview"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertNotContains(response, 'class="house-atmosphere"')
                for resource in resources:
                    self.assertNotContains(response, resource)

    def test_artistic_selector_preserves_the_board_and_selected_seed(self):
        self.client.force_login(self.staff)
        for seed in (2026, 42, 12345, 2412):
            with self.subTest(seed=seed):
                stable = self.client.get(self.url, {"seed": seed, "artwork": "stable"})
                artistic = self.client.get(self.url, {"seed": seed, "artwork": "artistic"})
                self.assertEqual(stable.context["cells"], artistic.context["cells"])
                self.assertEqual(artistic.context["artwork"], "artistic")
                self.assertContains(artistic, 'class="studio-new-svg"', count=24)
                self.assertContains(artistic, 'value="artistic" selected')
                self.assertContains(artistic, f'href="?seed={seed}&amp;artwork=artistic"')
                self.assertTemplateUsed(artistic, "games/studio_house/scene.html")
                self.assertTemplateUsed(artistic, "games/studio_house/landscape.html")

                markup = HouseMarkup(artistic.content.decode())
                self.assertEqual(set(markup.cells), set(range(1, 25)))
                self.assertTrue(all(count == 1 for count in markup.ids.values()))
                self.assertEqual(markup.svg_references - markup.ids.keys(), set())
                for day, attrs in HouseMarkup(stable.content.decode()).cells.items():
                    for attr in ("data-theme", "data-shape", "data-palette"):
                        self.assertEqual(markup.cells[day][attr], attrs[attr])
                    self.assertEqual(markup.cells[day]["style"].split(), attrs["style"].split())

        fallback = self.client.get(self.url, {"artwork": "invalid"})
        self.assertEqual(fallback.context["artwork"], "stable")
        self.assertNotContains(fallback, 'class="studio-new-svg"')

    def test_gallery_displays_both_collections_in_the_selected_format(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("games:artwork_studio"), {"format": "tall"})
        self.assertContains(response, 'class="studio-new-svg"', count=24)
        self.assertContains(response, 'viewBox="0 0 130 480"', count=48)
        markup = HouseMarkup(response.content.decode())
        self.assertEqual(markup.face_count, 24)
        self.assertTrue(all(count == 1 for count in markup.ids.values()))
        self.assertEqual(markup.svg_references - markup.ids.keys(), set())
