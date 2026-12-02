import hashlib
import re
from datetime import timedelta
from unittest.mock import patch
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .design.decorations import boxes_overlap, make_box, transform_box
from .design.generator import generate_calendar_design
from .layout import generate_calendar_layout
from .models import AdventCalendar, PlayerSeason
from .templatetags.calendar_artwork import RENDER_COMPOSITIONS, SCENE_COMPOSITIONS
from .test_paper_artwork import DIMENSIONS, FACE, sample_cell


TRADITIONAL_THEMES = (
    "christmas_wreath", "christmas_ornaments", "christmas_clock", "nutcracker",
    "pine_cones", "mistletoe", "candlelight",
)


class TraditionalArtworkTests(SimpleTestCase):
    def test_all_seven_formats_keep_drawing_and_number_proportions(self):
        for theme in TRADITIONAL_THEMES:
            build = RENDER_COMPOSITIONS[theme]
            for width, height in DIMENSIONS:
                with self.subTest(theme=theme, size=(width, height)):
                    cell = sample_cell(theme, width, height)
                    geometry = cell["geometry"]
                    composition = build(geometry)
                    self.assertEqual(composition, build(geometry))
                    scene = composition["scene"]
                    artwork = transform_box(composition["bounds"], **scene)
                    number_zone = composition["number_zone"]
                    for box in (artwork, number_zone):
                        self.assertGreaterEqual(box["x"], 0)
                        self.assertGreaterEqual(box["y"], 0)
                        self.assertLessEqual(box["x"] + box["width"], width)
                        self.assertLessEqual(box["y"] + box["height"], height)
                    for mote in composition["motes"]:
                        radius = mote["scale"] * 5
                        box = make_box(mote["x"] - radius, mote["y"] - radius, 2 * radius, 2 * radius)
                        self.assertFalse(boxes_overlap(box, artwork) or boxes_overlap(box, number_zone))
                    if composition["concentric"]:
                        self.assertEqual(theme, "christmas_wreath")
                        self.assertEqual(scene["x"], composition["number"]["x"])
                        self.assertEqual(scene["y"], composition["number"]["y"])
                    else:
                        self.assertFalse(boxes_overlap(number_zone, artwork))
                    if geometry["ratio"] > 1.25:
                        self.assertLess(composition["number"]["x"], artwork["x"])

                    svg = ElementTree.fromstring(render_to_string(FACE, {"cell": cell}))
                    self.assertEqual(svg.get("viewBox"), f"0 0 {width} {height}")
                    self.assertEqual(svg.find("rect").get("fill"), cell["palette"]["background"])
                    drawing = svg.find(".//g[@class='traditional-scene']")
                    self.assertEqual(
                        drawing.get("transform"), f"translate({scene['x']} {scene['y']}) scale({scene['scale']})",
                    )
                    numbers = svg.findall(".//text[@class='cell-number']")
                    self.assertEqual(len(numbers), 1)
                    self.assertEqual(numbers[0].text, "24")
                    self.assertAlmostEqual(float(numbers[0].get("font-size")), min(width, height) / 5)
                    self.assertIsNone(numbers[0].get("transform"))
                    self.assertEqual(numbers[0].get("style"), "font-weight: normal")
                    self.assertIsNone(svg.find(".//linearGradient"))
                    self.assertIsNone(svg.find(".//radialGradient"))
                    self.assertIsNone(svg.find(".//animate"))
                    self.assertIsNone(svg.find(".//animateTransform"))

    def test_svg_ids_and_fragments_are_unique_across_repeated_scenes(self):
        cells = [sample_cell(theme, 180, 205) for theme in TRADITIONAL_THEMES]
        template = Template(
            '<main>{% for cell in cells %}{% include "games/components/cell_face.html" %}{% endfor %}</main>'
        )
        context = Context({"cells": cells * 2})
        rendered = template.render(context)
        self.assertEqual(rendered, template.render(context))
        all_ids = set()
        for svg in ElementTree.fromstring(rendered):
            svg_ids = [element.attrib["id"] for element in svg.iter() if "id" in element.attrib]
            self.assertEqual(len(svg_ids), len(set(svg_ids)))
            self.assertTrue(all_ids.isdisjoint(svg_ids))
            all_ids.update(svg_ids)
            for use in svg.findall(".//use"):
                self.assertIn(use.get("href")[1:], svg_ids)

    def test_clock_has_static_roman_hour_labels_distinct_from_cell_number(self):
        cell = sample_cell("christmas_clock", 180, 205)
        svg = ElementTree.fromstring(render_to_string(FACE, {"cell": cell}))
        hours = [label.text for label in svg.findall(".//text[@class='clock-hour']")]
        self.assertEqual(hours, ["XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"])
        self.assertEqual(svg.find(".//text[@class='cell-number']").text, "24")

    def test_other_seventeen_facades_match_the_previous_rendering(self):
        baseline = {
            2026: "e39cb72d2b36ee5365fa226e6a6628003c4adef250be005394da9e1e335ac955",
            42: "05b523c50aa872db54b3185fe89f183a6a8ee200d0052c8a910fcf0c0de991bf",
            12345: "50c7ff51eb613a42dcc28f10b9d6753271966a729e5af4e937bd9655b32912dd",
            2412: "8f239d23ea1b5e7ec4342639ac3d24a85185988773e3f49b17bb985904ee8aba",
        }
        registry_at_this_stage = {
            theme: build for theme, build in RENDER_COMPOSITIONS.items()
            if theme not in SCENE_COMPOSITIONS
        }
        for seed, digest in baseline.items():
            with self.subTest(seed=seed):
                design = generate_calendar_design(generate_calendar_layout(seed=seed))
                other_cells = [cell for cell in design["cells"] if cell["theme"] not in TRADITIONAL_THEMES]
                self.assertEqual(len(other_cells), 17)
                with patch("games.templatetags.calendar_artwork.RENDER_COMPOSITIONS", registry_at_this_stage):
                    unchanged_svg = "".join(render_to_string(FACE, {"cell": cell}) for cell in other_cells)
                self.assertEqual(hashlib.sha256(unchanged_svg.encode()).hexdigest(), digest)
                board = render_to_string("games/components/calendar_board.html", {"cells": design["cells"]})
                self.assertEqual(board.count('class="traditional-scene"'), 7)
                ids = re.findall(r'\bid="([^"]+)"', board)
                self.assertEqual(len(ids), len(set(ids)))


class FrozenTraditionalArtworkTests(TestCase):
    def test_edition_renders_new_scenes_on_player_board_and_both_admin_previews(self):
        now = timezone.now()
        calendar = AdventCalendar.objects.create(
            year=2026, title="Archive", layout_seed=42, is_published=True, is_finalized=True,
            starts_at=now - timedelta(days=40), ends_at=now - timedelta(days=10),
        )
        stored = calendar.board_design
        cells = {cell["theme"]: cell for cell in stored["cells"]}
        for theme in TRADITIONAL_THEMES:
            self.assertEqual(cells[theme]["composition"]["mode"], "placeholder")
        player = get_user_model().objects.create_superuser(email="lutin@example.test", nickname="Lutin")
        PlayerSeason.objects.create(calendar=calendar, user=player)
        self.client.force_login(player)
        for name, args in (
            ("games:player_calendar", [calendar.year]), ("games:calendar_preview", []),
            ("admin:games_adventcalendar_board", [calendar.pk]),
        ):
            with self.subTest(view=name):
                page = self.client.get(reverse(name, args=args))
                if name == "games:player_calendar":
                    self.assertContains(page, 'class="house-scenery"')
                    self.assertContains(page, 'class="studio-new-svg"', count=24)
                    self.assertContains(page, 'data-artwork-subject=', count=24)
                    self.assertContains(page, 'class="calendar-cell"', count=24)
                else:
                    self.assertContains(page, 'class="traditional-scene"', count=7)
                    self.assertContains(page, 'class="paper-cartouche"', count=6)
        calendar.refresh_from_db()
        self.assertEqual(calendar.board_design, stored)
