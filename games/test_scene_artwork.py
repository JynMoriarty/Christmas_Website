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

from .design.constants import THEMES
from .design.decorations import box_is_inside, boxes_overlap, make_box, transform_box
from .design.generator import generate_calendar_design
from .layout import generate_calendar_layout
from .models import AdventCalendar, PlayerSeason
from .templatetags.calendar_artwork import RENDER_COMPOSITIONS, SCENE_COMPOSITIONS
from .test_paper_artwork import DIMENSIONS, FACE, sample_cell


class SceneArtworkTests(SimpleTestCase):
    def test_all_six_artworks_fit_the_seven_formats(self):
        for theme, build in SCENE_COMPOSITIONS.items():
            for width, height in DIMENSIONS:
                with self.subTest(theme=theme, width=width, height=height):
                    cell = sample_cell(theme, width, height)
                    geometry = cell["geometry"]
                    composition = build(geometry)
                    self.assertEqual(composition, build(geometry))
                    scene = composition["scene"]
                    artwork = transform_box(composition["bounds"], **scene)
                    number_zone = composition["number_zone"]
                    area = make_box(0, 0, width, height)
                    self.assertTrue(box_is_inside(artwork, area))
                    self.assertTrue(box_is_inside(number_zone, area))
                    self.assertFalse(boxes_overlap(number_zone, artwork))
                    self.assertGreaterEqual(len(composition["motes"]), 5)
                    scale = composition["scale"]
                    ornaments = [
                        make_box(ornament["x"] - 25 * scale, ornament["y"] - 6 * scale, 50 * scale, 12 * scale)
                        for ornament in composition.get("ornaments", ())
                    ]
                    if geometry["ratio"] <= 0.5 or geometry["ratio"] >= 2.6:
                        self.assertEqual(len(ornaments), 2)
                    for box in ornaments:
                        self.assertTrue(box_is_inside(box, area))
                        self.assertFalse(boxes_overlap(artwork, box) or boxes_overlap(number_zone, box))
                    for mote in composition["motes"]:
                        radius = mote["scale"] * 5
                        box = make_box(mote["x"] - radius, mote["y"] - radius, 2 * radius, 2 * radius)
                        self.assertFalse(any(boxes_overlap(box, reserved) for reserved in (artwork, number_zone, *ornaments)))
                    if geometry["ratio"] > 1.25:
                        self.assertLess(composition["number"]["x"], artwork["x"])
                    else:
                        self.assertLess(composition["number"]["y"], artwork["y"])

                    svg = ElementTree.fromstring(render_to_string(FACE, {"cell": cell}))
                    self.assertEqual(svg.get("viewBox"), f"0 0 {width} {height}")
                    self.assertEqual(svg.find("rect").get("fill"), cell["palette"]["background"])
                    drawing = svg.find(".//g[@class='scene-artwork']")
                    self.assertEqual(
                        drawing.get("transform"), f"translate({scene['x']} {scene['y']}) scale({scene['scale']})",
                    )
                    numbers = svg.findall(".//text[@class='cell-number']")
                    self.assertEqual(len(numbers), 1)
                    self.assertEqual(numbers[0].text, "24")
                    self.assertAlmostEqual(float(numbers[0].get("font-size")), min(width, height) / 5)
                    self.assertIsNone(numbers[0].get("transform"))
                    self.assertTrue({"linearGradient", "radialGradient", "animate", "image"}.isdisjoint(
                        {element.tag for element in svg.iter()},
                    ))

    def test_landscapes_add_trees_and_houses_when_the_available_width_grows(self):
        for theme in ("snowy_chalet", "winter_village"):
            with self.subTest(theme=theme):
                build = SCENE_COMPOSITIONS[theme]
                counts = []
                for width, height in ((180, 205), (420, 170), (480, 130)):
                    cell = sample_cell(theme, width, height)
                    composition = build(cell["geometry"])
                    self.assertGreater(composition["scene"]["scale"] / composition["scale"], 0.5)
                    counts.append(len(composition["extensions"]))
                    if theme == "winter_village":
                        svg = ElementTree.fromstring(render_to_string(FACE, {"cell": cell}))
                        self.assertEqual(len(svg.findall(".//g[@class='village-home']")), 4 + counts[-1])
                self.assertEqual(counts, [0, 2, 4])

    def test_repeated_villages_keep_their_svg_references_local(self):
        cell = sample_cell("winter_village", 420, 170)
        template = Template(
            '<main>{% for cell in cells %}{% include "games/components/cell_face.html" %}{% endfor %}</main>'
        )
        rendered = template.render(Context({"cells": [cell, cell]}))
        seen = set()
        for svg in ElementTree.fromstring(rendered):
            ids = {element.attrib["id"] for element in svg.iter() if "id" in element.attrib}
            self.assertTrue(ids)
            self.assertTrue(seen.isdisjoint(ids))
            for use in svg.findall(".//use"):
                self.assertIn(use.get("href")[1:], ids)
            seen.update(ids)

    def test_all_twenty_four_facades_and_no_changes_to_the_previous_eighteen(self):
        previous_svg_hashes = {
            2026: "4c8048ed1d77e06e001c98ba7df8722556aae6f6d1e9e6651df9a8c9d54c3996",
            42: "0d1912c530ad9ed2a6fe53b53057902a31e2f981879cd4283c08526596a2ba91",
            12345: "063ff8965288f011210b27e471c0537098d4d92c0e6711f3cb209b68628286e4",
            2412: "9ee89017803f99542dc8d22497ac3bf069e0db8d5e332d60c39472c120113b0d",
        }
        for seed, digest in previous_svg_hashes.items():
            with self.subTest(seed=seed):
                design = generate_calendar_design(generate_calendar_layout(seed=seed))
                self.assertEqual((design["layout_version"], design["design_version"]), (5, 3))
                cells = design["cells"]
                self.assertCountEqual([cell["theme"] for cell in cells], THEMES)
                self.assertTrue(all(cell["composition"]["template"] or cell["theme"] in RENDER_COMPOSITIONS for cell in cells))
                old_cells = [cell for cell in cells if cell["theme"] not in SCENE_COMPOSITIONS]
                unchanged = "".join(render_to_string(FACE, {"cell": cell}) for cell in old_cells)
                self.assertEqual(len(old_cells), 18)
                self.assertEqual(hashlib.sha256(unchanged.encode()).hexdigest(), digest)
                board = render_to_string("games/components/calendar_board.html", {"cells": cells})
                self.assertEqual(board.count('class="scene-artwork"'), 6)
                ids = re.findall(r'\bid="([^"]+)"', board)
                self.assertEqual(len(ids), len(set(ids)))

                faces = re.findall(r'<svg\s+class="cell-face-svg".*?</svg>', board, re.DOTALL)
                self.assertEqual(len(faces), 24)
                self.assertTrue(all("<!-- Composition personnalisée -->" in face for face in faces))
                previous = {theme: build for theme, build in RENDER_COMPOSITIONS.items() if theme not in SCENE_COMPOSITIONS}
                with patch("games.templatetags.calendar_artwork.RENDER_COMPOSITIONS", previous):
                    old_board = render_to_string("games/components/calendar_board.html", {"cells": cells})
                old_faces = re.findall(r'<svg\s+class="cell-face-svg".*?</svg>', old_board, re.DOTALL)
                for cell, before, after in zip(cells, old_faces, faces, strict=True):
                    if cell["theme"] not in SCENE_COMPOSITIONS:
                        self.assertEqual(before, after)


class FrozenSceneArtworkTests(TestCase):
    def test_frozen_calendar_and_both_staff_views_show_all_twenty_four_artworks(self):
        now = timezone.now()
        calendar = AdventCalendar.objects.create(
            year=2026, title="Archive", layout_seed=42, is_published=True, is_finalized=True,
            starts_at=now - timedelta(days=40), ends_at=now - timedelta(days=10),
        )
        stored = calendar.board_design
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
                    self.assertContains(page, 'class="scene-artwork"', count=6)
                    self.assertContains(page, "<!-- Composition personnalisée -->", count=24)
        calendar.refresh_from_db()
        self.assertEqual(calendar.board_design, stored)
