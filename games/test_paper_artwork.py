import hashlib
import json
import re
from copy import deepcopy
from datetime import timedelta
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.template import Context, Template
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from .design.compositions import build_composition
from .design.constants import PALETTES, THEMES_BY_PALETTE
from .design.decorations import box_is_inside, boxes_overlap, circle_overlaps_box, make_box, transform_box
from .design.generator import generate_calendar_design
from .design.geometry import build_geometry
from .design.themes.winter_botanical import SPRIG_BOUNDS
from .layout import generate_calendar_layout
from .models import AdventCalendar, PlayerSeason
from .templatetags.calendar_artwork import RENDER_COMPOSITIONS, render_cell_artwork


FACE = "games/components/cell_face.html"
DIMENSIONS = ((180, 205), (130, 130), (150, 350), (240, 240), (420, 170), (480, 130), (130, 480))
PATTERN_THEMES = ("striped_paper", "star_paper", "tartan_paper")
PAPER_THEMES = (*PATTERN_THEMES, "christmas_embroidery", "snowflakes", "winter_botanical")


def sample_cell(theme, width, height):
    palette = next(name for name, themes in THEMES_BY_PALETTE.items() if theme in themes)
    cell = {"theme": theme, "x": 0, "y": 0, "width": width, "height": height, "day_number": 24}
    geometry = build_geometry(cell, width, height)
    composition = build_composition(theme, geometry)
    return {
        **cell,
        "geometry": geometry,
        "composition": composition,
        "number": composition["number"],
        "palette": PALETTES[palette],
    }


class PaperArtworkTests(SimpleTestCase):
    def test_all_six_faces_scale_uniformly_and_render_one_horizontal_number(self):
        for theme in PAPER_THEMES:
            builder = RENDER_COMPOSITIONS[theme]
            for width, height in DIMENSIONS:
                with self.subTest(theme=theme, size=(width, height)):
                    cell = sample_cell(theme, width, height)
                    geometry = cell["geometry"]
                    composition = builder(geometry)
                    self.assertEqual(composition, builder(geometry))
                    self.assertEqual(composition["scale"], min(width, height) / 180)
                    face = ElementTree.fromstring(render_to_string(FACE, {"cell": cell}))
                    self.assertEqual(face.get("viewBox"), f"0 0 {width} {height}")
                    self.assertEqual(face.find("rect").get("fill"), cell["palette"]["background"])
                    self.assertEqual(len(face.findall(".//text")), 1)
                    number = face.find(".//text")
                    self.assertEqual(number.text, "24")
                    self.assertEqual(float(number.get("x")), width / 2)
                    self.assertEqual(float(number.get("y")), height / 2)
                    self.assertAlmostEqual(float(number.get("font-size")), min(width, height) / 5)
                    self.assertIsNone(number.get("transform"))
                    self.assertIsNone(face.find(".//linearGradient"))
                    self.assertIsNone(face.find(".//radialGradient"))
                    self.assertIsNotNone(face.find(".//g[@class='paper-cartouche']"))
                    if theme in PATTERN_THEMES:
                        pattern = face.find(".//pattern")
                        self.assertEqual(pattern.get("patternUnits"), "userSpaceOnUse")
                        self.assertTrue(pattern.get("patternTransform").startswith(f"scale({composition['scale']})"))

    def test_internal_svg_references_are_local_and_unique_even_for_repeated_cells(self):
        cells = [sample_cell(theme, 180, 205) for theme in PAPER_THEMES]
        template = Template(
            '<main>{% for cell in cells %}{% include "games/components/cell_face.html" %}{% endfor %}</main>'
        )
        context = Context({"cells": cells * 2})
        before = deepcopy(context["cells"])
        html = template.render(context)
        self.assertEqual(template.render(context), html)
        self.assertEqual(context["cells"], before)
        seen = set()
        for svg in ElementTree.fromstring(html):
            names = {element.attrib["id"] for element in svg.iter() if "id" in element.attrib}
            self.assertTrue(names)
            self.assertFalse(seen.intersection(names))
            seen.update(names)
            for use in svg.findall(".//use"):
                self.assertIn(use.get("href")[1:], names)
            for fragment in re.findall(r"url\(#([\w-]+)\)", ElementTree.tostring(svg, encoding="unicode")):
                self.assertIn(fragment, names)

    def test_decorations_avoid_the_number_and_each_other_in_all_formats(self):
        for width, height in DIMENSIONS:
            with self.subTest(size=(width, height)):
                cell = sample_cell("snowflakes", width, height)
                geometry = cell["geometry"]
                scale = geometry["unit"] / 180
                face_bounds = make_box(0, 0, width, height)
                snow = RENDER_COMPOSITIONS["snowflakes"](geometry)
                flakes = [make_box(
                    item["x"] - 20 * item["scale"], item["y"] - 20 * item["scale"],
                    40 * item["scale"], 40 * item["scale"],
                ) for item in snow["flakes"]]
                self.assertGreaterEqual(len(flakes), 4)
                reserved_circle = {"x": width / 2, "y": height / 2, "radius": 41 * scale}
                self.assertFalse(any(circle_overlaps_box(reserved_circle, box) for box in flakes))
                self.assert_disjoint_boxes(flakes, face_bounds)

                botanics = RENDER_COMPOSITIONS["winter_botanical"](geometry)
                branches = [transform_box(SPRIG_BOUNDS, **item) for item in botanics["sprigs"]]
                self.assertGreaterEqual(len(branches), 4)
                cartouche = make_box(width / 2 - 51 * scale, height / 2 - 34 * scale, 102 * scale, 68 * scale)
                self.assert_disjoint_boxes([cartouche, *branches], face_bounds)

                embroidery = RENDER_COMPOSITIONS["christmas_embroidery"](geometry)
                rows = embroidery["rows"]
                self.assertGreaterEqual(len(rows), 2)
                self.assertEqual(len(rows), len({row["y"] for row in rows}))
                self.assertTrue(all(abs(row["y"]) - 16 > 39 for row in rows))
                if height / width > 2:
                    self.assertGreater(len(rows), 2)
                if width / height > 2:
                    self.assertGreater(len(rows[0]["positions"]), 4)

    def assert_disjoint_boxes(self, boxes, bounds):
        for index, box in enumerate(boxes):
            self.assertTrue(box_is_inside(box, bounds))
            self.assertFalse(any(boxes_overlap(box, other) for other in boxes[:index]))

    def test_frozen_snapshots_and_nonadapted_faces_are_unchanged(self):
        baseline = {
            2026: "d126c1ab17dca2d1b1a312eb0704f43438247d005fd62ef15b434f4510eccca7",
            42: "7225aa6602069ebb60393ed562e47aa5f2c8727a9e26cdd04d532e0f900b75ff",
            12345: "73a180604d36e58878f270c97596f01dc4143380ee3d03526b7a7bae488a878b",
            2412: "5deeb282731a2e062527b29443be4317d85966d212009135a84f49466e628202",
        }
        for seed, expected_hash in baseline.items():
            with self.subTest(seed=seed):
                design = generate_calendar_design(generate_calendar_layout(seed=seed))
                original = deepcopy(design)
                payload = json.dumps(design, sort_keys=True, separators=(",", ":")).encode()
                self.assertEqual(hashlib.sha256(payload).hexdigest(), expected_hash)
                unchanged = [cell for cell in design["cells"] if cell["theme"] not in RENDER_COMPOSITIONS]
                self.assertEqual(len(unchanged), 5)
                for cell in unchanged:
                    self.assertIs(render_cell_artwork(None, cell), cell)
                result = render_to_string("games/components/calendar_board.html", {"cells": design["cells"]})
                self.assertEqual(result.count('class="paper-cartouche"'), 6)
                self.assertEqual(design, original)


class FrozenPaperArtworkTests(TestCase):
    def test_archived_player_board_and_both_admin_previews_render_legacy_placeholders(self):
        now = timezone.now()
        calendar = AdventCalendar.objects.create(
            year=2026, title="Archive", layout_seed=42, is_published=True, is_finalized=True,
            starts_at=now - timedelta(days=40), ends_at=now - timedelta(days=10),
        )
        saved_board = deepcopy(calendar.board_design)
        new_cells = [cell for cell in saved_board["cells"] if cell["theme"] in PAPER_THEMES]
        self.assertTrue(all(cell["composition"]["mode"] == "placeholder" for cell in new_cells))
        player = get_user_model().objects.create_superuser(email="lutin@example.test", nickname="Lutin")
        PlayerSeason.objects.create(calendar=calendar, user=player)
        self.client.force_login(player)
        for name, args in (
            ("games:player_calendar", [calendar.year]),
            ("games:calendar_preview", []),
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
                    self.assertContains(page, 'class="paper-cartouche"', count=6)
        calendar.refresh_from_db()
        self.assertEqual(calendar.board_design, saved_board)
