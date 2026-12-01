from django.test import SimpleTestCase
from collections import Counter
from itertools import combinations
from math import hypot
from xml.etree import ElementTree

from django.template.loader import render_to_string
from django.utils.translation import override

from games.design.compositions import build_composition
from games.design.themes.bells import (
    build_bells_composition,
)

from games.design.decorations import (
    botanical_branch_box,
    box_is_inside,
    boxes_overlap,
    circle_overlaps_box,
    floral_corner_box,
    make_box,
    place_stars,
    transform_box,
)

from games.design.geometry import build_geometry, inset_rectangle

from games.design.themes.forest import (
    GIFTS_BOUNDS,
    TREE_BOUNDS,
    build_forest_composition,
)
from games.design.themes.poinsettias import FLOWER_RADIUS, flower_box
from games.design.themes.starry_night import (
    constellation_box,
    corner_boxes,
    moon_circle,
    number_box,
)
from games.design.constants import PALETTES, PALETTE_DISTRIBUTION
from .layout import (
    generate_calendar_layout,
    polygon_area,
    CALENDAR_WIDTH,
    CALENDAR_HEIGHT,
    MIN_DOOR_WIDTH,
    MIN_DOOR_HEIGHT,
)
import json

from django.test import SimpleTestCase

from games.layout import generate_calendar_layout

from games.design.generator import generate_calendar_design
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .models import (
    AdventCalendar,
    AdventDay,
    PlayerSeason,
    AnswerChoice,
)


class CalendarTests(TestCase):

    def setUp(self):

        self.now = timezone.now()

        self.calendar = AdventCalendar.objects.create(
            year=2026,
            title="Christmas Games",
            starts_at=self.now - timedelta(days=1),
            ends_at=self.now + timedelta(days=10),
            is_published=True,
            registration_enabled=True,
        )

    def test_calendar_is_running(self):
        self.assertTrue(self.calendar.is_running)

    def test_registration_is_open(self):
        self.assertTrue(self.calendar.can_join)

    def test_shop_is_open(self):
        self.assertTrue(self.calendar.shop_is_open)

    def test_unpublished_calendar(self):
        self.calendar.is_published = False

        self.assertFalse(self.calendar.is_running)
        self.assertFalse(self.calendar.can_join)
        self.assertFalse(self.calendar.shop_is_open)

    def test_invalid_calendar_dates(self):
        self.calendar.ends_at = (
            self.calendar.starts_at - timedelta(days=1)
        )

        with self.assertRaises(ValidationError):
            self.calendar.full_clean()

    def test_available_day(self):

        day = AdventDay.objects.create(
            calendar=self.calendar,
            day_number=1,
            starts_at=self.now - timedelta(hours=1),
            ends_at=self.now + timedelta(hours=1),
            is_published=True,
        )

        self.assertTrue(day.is_available)

    def test_future_day_is_locked(self):

        day = AdventDay.objects.create(
            calendar=self.calendar,
            day_number=2,
            starts_at=self.now + timedelta(days=1),
            ends_at=self.now + timedelta(days=2),
            is_published=True,
        )

        self.assertFalse(day.is_available)

    def test_expired_day(self):

        day = AdventDay.objects.create(
            calendar=self.calendar,
            day_number=3,
            starts_at=self.now - timedelta(hours=2),
            ends_at=self.now - timedelta(hours=1),
            is_published=True,
        )

        self.assertFalse(day.is_available)

    def test_calendar_end_closes_shop(self):

        self.calendar.ends_at = (
            self.now - timedelta(hours=1)
        )

        self.assertFalse(self.calendar.shop_is_open)
        self.assertFalse(self.calendar.can_join)

    def test_finalized_calendar_is_closed(self):

        self.calendar.is_finalized = True

        self.assertFalse(self.calendar.is_running)
        self.assertFalse(self.calendar.can_join)
        self.assertFalse(self.calendar.shop_is_open)

    def test_unique_player_participation(self):

        user = get_user_model().objects.create_user(
            email="player@example.com",
            nickname="SnowPlayer",
            password="TestPassword2026!",
        )

        PlayerSeason.objects.create(
            user=user,
            calendar=self.calendar,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                PlayerSeason.objects.create(
                    user=user,
                    calendar=self.calendar,
                )

class SolutionVisibilityTests(TestCase):

    def setUp(self):

        self.now = timezone.now()

        self.calendar = AdventCalendar.objects.create(
            year=2026,
            title="Christmas Games",
            starts_at=self.now - timedelta(days=5),
            ends_at=self.now + timedelta(days=5),
            is_published=True,
        )

        self.day = AdventDay.objects.create(
            calendar=self.calendar,
            day_number=1,
            title="La suite mystérieuse",
            starts_at=self.now - timedelta(hours=1),
            ends_at=self.now + timedelta(hours=1),
            expected_answer="32",
            answer_explanation="Chaque nombre est doublé.",
            grading_notes="100 points avec justification.",
            is_published=True,
        )

    def test_one_base_attempt(self):

        self.assertEqual(
            self.day.base_attempts,
            1,
        )

    def test_question_visible_after_opening(self):

        self.assertTrue(
            self.day.can_view_question
        )

    def test_solution_hidden_before_closing(self):

        self.assertFalse(
            self.day.can_view_solution
        )

    def test_solution_visible_after_closing(self):

        self.day.ends_at = (
            self.now - timedelta(minutes=10)
        )

        self.assertTrue(
            self.day.can_view_solution
        )

    def test_unpublished_solution_hidden(self):

        self.day.ends_at = (
            self.now - timedelta(minutes=10)
        )

        self.day.is_published = False

        self.assertFalse(
            self.day.can_view_solution
        )

    def test_future_question_hidden(self):

        self.day.starts_at = (
            self.now + timedelta(days=1)
        )

        self.day.ends_at = (
            self.now + timedelta(days=2)
        )

        self.assertFalse(
            self.day.can_view_question
        )

    def test_cannot_reopen_finished_question(self):

        self.day.ends_at = (
            self.now - timedelta(minutes=10)
        )

        self.day.save(
            update_fields=["ends_at"]
        )

        self.day.ends_at = (
            self.now + timedelta(days=1)
        )

        with self.assertRaises(ValidationError):

            self.day.full_clean()

    def test_expected_answer_required(self):

        self.day.expected_answer = ""

        with self.assertRaises(ValidationError):

            self.day.full_clean()

    def test_grading_notes_storage(self):

        self.day.refresh_from_db()

        self.assertEqual(
            self.day.grading_notes,
            "100 points avec justification.",
        )

class QuestionTypeTests(TestCase):

    def setUp(self):

        self.calendar = AdventCalendar.objects.create(
            year=2026,
            title="Christmas Games",
        )

        self.day = AdventDay.objects.create(
            calendar=self.calendar,
            day_number=1,
            title="Énigme de test",
        )

    def test_default_question_type(self):

        self.assertEqual(
            self.day.question_type,
            AdventDay.QuestionType.TEXT,
        )

    def test_single_choice_question(self):

        self.day.question_type = (
            AdventDay.QuestionType.SINGLE
        )

        self.day.save()

        AnswerChoice.objects.create(
            day=self.day,
            text="32",
            position=1,
            is_correct=True,
        )

        AnswerChoice.objects.create(
            day=self.day,
            text="64",
            position=2,
            is_correct=False,
        )

        self.assertEqual(
            self.day.choices.count(),
            2,
        )

        self.assertEqual(
            self.day.choices.filter(
                is_correct=True
            ).count(),
            1,
        )

    def test_multiple_choice_question(self):

        self.day.question_type = (
            AdventDay.QuestionType.MULTIPLE
        )

        self.day.save()

        AnswerChoice.objects.create(
            day=self.day,
            text="2",
            position=1,
            is_correct=True,
        )

        AnswerChoice.objects.create(
            day=self.day,
            text="5",
            position=2,
            is_correct=False,
        )

        AnswerChoice.objects.create(
            day=self.day,
            text="8",
            position=3,
            is_correct=True,
        )

        self.assertEqual(
            self.day.choices.count(),
            3,
        )

        self.assertEqual(
            self.day.choices.filter(
                is_correct=True
            ).count(),
            2,
        )

    def test_answer_choices_ordering(self):

        AnswerChoice.objects.create(
            day=self.day,
            text="Troisième proposition",
            position=3,
        )

        AnswerChoice.objects.create(
            day=self.day,
            text="Première proposition",
            position=1,
        )

        AnswerChoice.objects.create(
            day=self.day,
            text="Deuxième proposition",
            position=2,
        )

        choices = list(
            self.day.choices.values_list(
                "text",
                flat=True,
            )
        )

        self.assertEqual(
            choices,
            [
                "Première proposition",
                "Deuxième proposition",
                "Troisième proposition",
            ],
        )



class CalendarLayoutTests(SimpleTestCase):

    def setUp(self):

        self.layout = generate_calendar_layout(
            seed=2026
        )

        self.doors = self.layout["doors"]


    def test_calendar_has_24_doors(self):

        self.assertEqual(len(self.doors), 24)


    def test_all_day_numbers_are_present(self):

        numbers = sorted(

            door["day_number"]

            for door in self.doors

        )

        self.assertEqual(
            numbers,
            list(range(1, 25)),
        )


    def test_same_seed_same_layout(self):

        self.assertEqual(

            generate_calendar_layout(2026),

            generate_calendar_layout(2026),

        )


    def test_different_seed_different_layout(self):

        self.assertNotEqual(

            generate_calendar_layout(2026),

            generate_calendar_layout(2027),

        )


    def test_unique_decorations(self):

        decorations = {

            door["decoration"]

            for door in self.doors

        }

        self.assertEqual(len(decorations), 24)


    def test_each_door_has_four_vertices(self):

        for door in self.doors:

            self.assertEqual(
                len(door["points"]),
                4,
            )


    def test_minimum_door_dimensions(self):

        for door in self.doors:

            self.assertGreaterEqual(
                door["width"],
                MIN_DOOR_WIDTH,
            )

            self.assertGreaterEqual(
                door["height"],
                MIN_DOOR_HEIGHT,
            )


    def test_doors_are_inside_calendar(self):

        for door in self.doors:

            for x, y in door["points"]:

                self.assertGreaterEqual(x, 0)
                self.assertGreaterEqual(y, 0)

                self.assertLessEqual(
                    x,
                    CALENDAR_WIDTH,
                )

                self.assertLessEqual(
                    y,
                    CALENDAR_HEIGHT,
                )


    def test_total_area(self):

        total = sum(

            polygon_area(door["points"])

            for door in self.doors

        )

        self.assertEqual(

            total,

            CALENDAR_WIDTH * CALENDAR_HEIGHT,

        )


    def test_doors_do_not_overlap(self):

        for index, first in enumerate(self.doors):

            for second in self.doors[index + 1:]:

                overlap_width = min(

                    first["x"] + first["width"],

                    second["x"] + second["width"],

                ) - max(

                    first["x"],

                    second["x"],

                )

                overlap_height = min(

                    first["y"] + first["height"],

                    second["y"] + second["height"],

                ) - max(

                    first["y"],

                    second["y"],

                )

                self.assertFalse(

                    overlap_width > 0

                    and overlap_height > 0

                )


    def test_door_sizes_are_varied(self):

        sizes = {

            (door["width"], door["height"])

            for door in self.doors

        }

        self.assertGreater(len(sizes), 1)


    def assert_valid_paving(self, layout):
        doors = layout["doors"]
        self.assertEqual(sorted(door["day_number"] for door in doors), list(range(1, 25)))
        self.assertEqual(
            sum(door["width"] * door["height"] for door in doors),
            CALENDAR_WIDTH * CALENDAR_HEIGHT,
        )
        self.assertGreater(len({(door["width"], door["height"]) for door in doors}), 1)

        board = make_box(0, 0, CALENDAR_WIDTH, CALENDAR_HEIGHT)
        for door in doors:
            self.assertGreaterEqual(door["width"], MIN_DOOR_WIDTH)
            self.assertGreaterEqual(door["height"], MIN_DOOR_HEIGHT)
            self.assertTrue(box_is_inside(door, board))
        for first, second in combinations(doors, 2):
            self.assertFalse(boxes_overlap(first, second))

    def test_multiple_seeds(self):
        for seed in range(10_000):
            with self.subTest(seed=seed):
                self.assert_valid_paving(generate_calendar_layout(seed))

    def test_seeds_that_previously_ran_out_of_splits(self):
        for seed in (1397, 1641, 5377, 7397, 7424):
            with self.subTest(seed=seed):
                layout = generate_calendar_layout(seed)
                self.assert_valid_paving(layout)
                self.assertEqual(layout, generate_calendar_layout(seed))


class CalendarDesignTests(SimpleTestCase):

    def setUp(self):

        self.layout = generate_calendar_layout(
            seed=2026
        )

        self.design = generate_calendar_design(
            self.layout
        )

    def test_total_cells(self):

        self.assertEqual(
            len(self.design["cells"]),
            24,
        )

    def test_unique_themes(self):

        themes = {
            cell["theme"]
            for cell in self.design["cells"]
        }

        self.assertEqual(len(themes), 24)

    def test_unique_day_numbers(self):

        numbers = sorted(
            cell["day_number"]
            for cell in self.design["cells"]
        )

        self.assertEqual(
            numbers,
            list(range(1, 25)),
        )

    def test_reproducible_design(self):

        self.assertEqual(
            self.design,
            generate_calendar_design(self.layout),
        )

    def test_geometry_preserved(self):

        for original, cell in zip(
            self.layout["doors"],
            self.design["cells"],
        ):

            for field in (
                "x",
                "y",
                "width",
                "height",
                "points",
            ):

                self.assertEqual(
                    original[field],
                    cell[field],
                )

    def test_positive_frame_dimensions(self):

        for cell in self.design["cells"]:

            for name in ("outer", "inner", "panel"):

                frame = cell["frame"][name]

                self.assertGreater(frame["width"], 0)
                self.assertGreater(frame["height"], 0)

    def test_four_corner_ornaments(self):

        for cell in self.design["cells"]:

            self.assertEqual(
                len(cell["frame"]["corners"]),
                4,
            )

    def test_json_serialization(self):

        restored = json.loads(
            json.dumps(self.design)
        )

        self.assertEqual(
            restored,
            self.design,
        )

    def test_palette_distribution(self):

        distribution = Counter(
            cell["palette_name"]
            for cell in self.design["cells"]
        )

        self.assertEqual(
            dict(distribution),
            PALETTE_DISTRIBUTION,
        )

    def test_first_collection_available(self):

        completed = [
            cell
            for cell in self.design["cells"]
            if cell["composition"]["template"]
        ]

        self.assertEqual(len(completed), 5)

    def test_artwork_dimensions(self):

        for cell in self.design["cells"]:

            composition = cell["composition"]

            if not composition["template"]:
                continue

            artwork = composition["artwork"]

            self.assertGreater(artwork["width"], 0)
            self.assertGreater(artwork["height"], 0)

            self.assertGreaterEqual(artwork["x"], 0)
            self.assertGreaterEqual(artwork["y"], 0)

            self.assertLessEqual(
                artwork["x"] + artwork["width"],
                cell["width"] + 0.000001,
            )

            self.assertLessEqual(
                artwork["y"] + artwork["height"],
                cell["height"] + 0.000001,
            )

    def test_pattern_has_medallion(self):

        for cell in self.design["cells"]:

            composition = cell["composition"]

            if composition["mode"] == "pattern":

                self.assertTrue(
                    composition["medallion"]
                )

                self.assertGreater(
                    composition["pattern_scale"],
                    0,
                )

class HollyCompositionTests(SimpleTestCase):
    DIMENSIONS = (
        (180, 205),
        (130, 130),
        (150, 350),
        (240, 240),
        (420, 170),
        (480, 130),
        (130, 480),
    )

    def make_geometry(self, width, height):
        return build_geometry(
            {"x": 0, "y": 0, "width": width, "height": height},
            CALENDAR_WIDTH,
            CALENDAR_HEIGHT,
        )

    def render_face(self, width, height, day_number=12):
        geometry = self.make_geometry(width, height)
        composition = build_composition("holly_paper", geometry)
        cell = {
            "width": width,
            "height": height,
            "day_number": day_number,
            "palette": PALETTES["ivory"],
            "composition": composition,
            "number": composition["number"],
        }
        with override("fr"):
            svg = render_to_string("games/components/cell_face.html", {"cell": cell})
        return ElementTree.fromstring(svg)

    def test_composition_is_reproducible_and_uses_full_face(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                geometry = self.make_geometry(width, height)
                composition = build_composition("holly_paper", geometry)
                self.assertEqual(composition, build_composition("holly_paper", geometry))
                self.assertEqual(composition["mode"], "full_face")
                self.assertEqual(composition["frame"], "none")

    def test_adaptive_face_preserves_proportions_and_paint_order(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                svg = self.render_face(width, height)
                scale = min(width, height) / 180
                self.assertEqual(svg.attrib["viewBox"], f"0 0 {width} {height}")
                self.assertEqual(
                    [element.tag for element in svg],
                    ["rect", "defs", "rect", "ellipse", "ellipse", "text"],
                )
                background, defs, paper, outer, inner, number = svg
                pattern = defs.find("pattern")
                self.assertEqual(background.attrib["fill"], "#F5E9D2")
                self.assertEqual(paper.attrib["width"], str(width))
                self.assertEqual(paper.attrib["height"], str(height))
                self.assertEqual(paper.attrib["fill"], f'url(#{pattern.attrib["id"]})')
                self.assertEqual(pattern.attrib["patternUnits"], "userSpaceOnUse")
                self.assertEqual(pattern.attrib["width"], "36")
                self.assertEqual(pattern.attrib["height"], "34")
                self.assertEqual(pattern.attrib["patternTransform"], f"scale({scale})")
                self.assertEqual(outer.attrib["fill"], "#F5E9D2")
                self.assertEqual(inner.attrib["fill"], "none")
                for ellipse, rx, ry, stroke in ((outer, 32, 27, 2), (inner, 27, 22, 0.7)):
                    self.assertEqual(ellipse.attrib["stroke"], "#79532F")
                    cx, cy = float(ellipse.attrib["cx"]), float(ellipse.attrib["cy"])
                    self.assertEqual((cx, cy), (width / 2, height / 2))
                    self.assertAlmostEqual(float(ellipse.attrib["rx"]), rx * scale)
                    self.assertAlmostEqual(float(ellipse.attrib["ry"]), ry * scale)
                    self.assertAlmostEqual(float(ellipse.attrib["stroke-width"]), stroke * scale)
                    self.assertLess((rx + stroke / 2) * scale, min(cx, width - cx))
                    self.assertLess((ry + stroke / 2) * scale, min(cy, height - cy))
                self.assertEqual(number.text, "12")
                self.assertEqual(number.attrib["x"], outer.attrib["cx"])
                self.assertEqual(number.attrib["y"], outer.attrib["cy"])
                self.assertAlmostEqual(float(number.attrib["font-size"]), 27 * scale)
                self.assertEqual(number.attrib["fill"], "#543A2B")
                self.assertEqual(number.attrib["text-anchor"], "middle")
                self.assertEqual(number.attrib["dominant-baseline"], "central")

    def test_pattern_uses_the_validated_svg_paths_and_colors(self):
        pattern = self.render_face(180, 205).find("./defs/pattern")
        holly, star = pattern
        self.assertEqual(holly.attrib["transform"], "translate(18 15) rotate(-25) scale(0.85)")
        leaf, veins, berries = holly
        self.assertEqual(leaf.attrib, {
            "d": "M0 4L-5 0L-14 1L-11-5L-15-10L-7-10L-4-15L0-7L4-15L7-10L15-10L11-5L14 1L5 0Z",
            "fill": "#60786A",
            "stroke": "#344B3F",
            "stroke-width": "0.7",
        })
        self.assertEqual(veins.attrib, {
            "d": "M-12-8L0 4L12-8",
            "fill": "none",
            "stroke": "#C9A45C",
            "stroke-width": "0.7",
        })
        self.assertEqual(
            berries.attrib,
            {"fill": "#A02A28", "stroke": "#68252F", "stroke-width": "0.5"},
        )
        self.assertEqual(
            [berry.attrib for berry in berries],
            [
                {"cx": "-4", "cy": "5", "r": "3.2"},
                {"cx": "4", "cy": "5", "r": "3.2"},
                {"cx": "0", "cy": "10", "r": "3.2"},
            ],
        )
        star_path, = star
        self.assertEqual(star_path.attrib["fill"], "#B99859")
        self.assertEqual(
            " ".join(star_path.attrib["d"].split()),
            "M0 -5 L1 -1 L5 0 L1 1 L0 5 L-1 1 L-5 0 L-1 -1Z",
        )

    def test_pattern_ids_are_unique_per_cell(self):
        first = self.render_face(180, 205, day_number=8).find("./defs/pattern")
        second = self.render_face(180, 205, day_number=12).find("./defs/pattern")
        self.assertNotEqual(first.attrib["id"], second.attrib["id"])


class PoinsettiasCompositionTests(SimpleTestCase):
    DIMENSIONS = (
        (180, 205), (130, 130), (150, 350), (240, 240),
        (420, 170), (480, 130), (130, 480),
    )

    def build(self, width, height):
        geometry = build_geometry(
            {"x": 0, "y": 0, "width": width, "height": height},
            CALENDAR_WIDTH,
            CALENDAR_HEIGHT,
        )
        return build_composition("poinsettias", geometry)

    def render(self, composition, day_number=12):
        cell = {
            **composition["artwork"],
            "day_number": day_number,
            "palette": PALETTES["burgundy"],
            "composition": composition,
            "number": composition["number"],
        }
        with override("fr"):
            return ElementTree.fromstring(
                render_to_string("games/components/cell_face.html", {"cell": cell})
            )

    def test_reference_flower_positions(self):
        flowers = self.build(180, 205)["flowers"]
        self.assertEqual(
            [(f["x"], f["y"], f["scale"], f["rotation"]) for f in flowers],
            [(25, 30, 1.0, -10), (155, 25, 0.8, 20), (35, 167, 1.2, 15),
             (150, 175, 1.0, -15), (90, 63, 0.65, 30)],
        )
        self.assertFalse(box_is_inside(flower_box(flowers[0]), make_box(0, 0, 180, 205)))

    def test_adaptive_distribution_is_reproducible_and_balanced(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                composition = self.build(width, height)
                self.assertEqual(composition, self.build(width, height))
                self.assertEqual(composition["mode"], "full_face")
                self.assertEqual(composition["frame"], "none")
                flowers = composition["flowers"]
                scale = min(width, height) / 180
                for flower, size in zip(flowers, (1.0, 0.8, 1.2, 1.0)):
                    self.assertAlmostEqual(flower["scale"], size * scale)
                self.assertGreater(len({flower["rotation"] for flower in flowers}), 3)
                for first, second in combinations(flowers, 2):
                    distance = hypot(first["x"] - second["x"], first["y"] - second["y"])
                    self.assertGreaterEqual(
                        distance, 0.85 * FLOWER_RADIUS * (first["scale"] + second["scale"]),
                    )
                if max(width, height) >= 2 * min(width, height):
                    self.assertGreater(len(flowers), 5)
                    axis = "x" if width > height else "y"
                    length = max(width, height)
                    positions = sorted(flower[axis] for flower in flowers)
                    self.assertEqual({int(4 * position / length) for position in positions}, {0, 1, 2, 3})
                    self.assertLess(
                        max(end - start for start, end in zip(positions, positions[1:])),
                        min(width, height),
                    )

    def test_stars_avoid_flowers_and_medallion(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                composition = self.build(width, height)
                scale = min(width, height) / 180
                rx, ry = 30.85 * scale, 25.85 * scale
                medallion = make_box(width / 2 - rx, height / 2 - ry, 2 * rx, 2 * ry)
                reserved = [medallion, *map(flower_box, composition["flowers"])]
                self.assertGreater(len(composition["stars"]), 0)
                for star in composition["stars"]:
                    radius = 5 * star["scale"]
                    box = make_box(star["x"] - radius, star["y"] - radius, 2 * radius, 2 * radius)
                    self.assertFalse(any(boxes_overlap(box, area) for area in reserved))
                    self.assertTrue(box_is_inside(box, make_box(0, 0, width, height)))
                    reserved.append(box)
        self.assertGreater(len(self.build(480, 130)["stars"]), len(self.build(130, 130)["stars"]))

    def test_svg_clip_transforms_and_medallion(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                composition = self.build(width, height)
                svg = self.render(composition)
                self.assertEqual(svg.attrib["viewBox"], f"0 0 {width} {height}")
                self.assertEqual(svg[0].attrib, {"width": str(width), "height": str(height), "fill": "#68252F"})
                definition, clip = svg.find("defs")
                self.assertEqual(clip.tag, "clipPath")
                self.assertEqual(clip.attrib["clipPathUnits"], "userSpaceOnUse")
                self.assertEqual(clip.find("rect").attrib, {"width": str(width), "height": str(height)})
                flower_group = svg.find("g")
                self.assertEqual(flower_group.attrib["clip-path"], f'url(#{clip.attrib["id"]})')
                self.assertEqual(len(flower_group), len(composition["flowers"]))
                for use, flower in zip(flower_group, composition["flowers"]):
                    self.assertEqual(use.tag, "use")
                    self.assertEqual(use.attrib["href"], f'#{definition.attrib["id"]}')
                    self.assertEqual(
                        use.attrib["transform"],
                        f'translate({flower["x"]} {flower["y"]}) '
                        f'rotate({flower["rotation"]}) scale({flower["scale"]})',
                    )
                star_paths = svg.findall("./g/path")
                self.assertEqual(len(star_paths), len(composition["stars"]))
                self.assertTrue(all(path.attrib["fill"] == "#C9A45C" for path in star_paths))

                scale = min(width, height) / 180
                self.assertEqual([element.tag for element in svg[-3:]], ["ellipse", "ellipse", "text"])
                outer, inner = svg.iter("ellipse")
                self.assertEqual(outer.attrib["fill"], "#68252F")
                self.assertEqual(inner.attrib["fill"], "none")
                for ellipse, rx, ry, stroke_width, stroke in (
                    (outer, 30, 25, 1.7, "#E8D19C"),
                    (inner, 26, 21, 0.7, "#B99859"),
                ):
                    self.assertEqual(float(ellipse.attrib["cx"]), width / 2)
                    self.assertEqual(float(ellipse.attrib["cy"]), height / 2)
                    self.assertAlmostEqual(float(ellipse.attrib["rx"]), rx * scale)
                    self.assertAlmostEqual(float(ellipse.attrib["ry"]), ry * scale)
                    self.assertAlmostEqual(float(ellipse.attrib["stroke-width"]), stroke_width * scale)
                    self.assertEqual(ellipse.attrib["stroke"], stroke)
                number, = svg.iter("text")
                self.assertEqual(number.text, "12")
                self.assertEqual(number.attrib["x"], outer.attrib["cx"])
                self.assertEqual(number.attrib["y"], outer.attrib["cy"])
                self.assertAlmostEqual(float(number.attrib["font-size"]), 28 * scale)
                self.assertEqual(number.attrib["fill"], "#F5E9D2")
                self.assertEqual(number.attrib["text-anchor"], "middle")
                self.assertEqual(number.attrib["dominant-baseline"], "central")

    def test_svg_flower_definition_paths_and_layering(self):
        leaves, petals, heart, dots = self.render(self.build(180, 205)).find("./defs/g")
        self.assertEqual(leaves.attrib, {"fill": "#60786A", "stroke": "#B99859", "stroke-width": "0.6"})
        self.assertEqual(petals.attrib, {"fill": "#A94B46", "stroke": "#E8D19C", "stroke-width": "0.6"})
        self.assertEqual([leaf.attrib["transform"] for leaf in leaves], [f"rotate({a})" for a in range(30, 360, 60)])
        self.assertEqual([petal.attrib["transform"] for petal in petals], [f"rotate({a})" for a in range(0, 360, 60)])
        for leaf in leaves:
            outline, veins = leaf
            self.assertEqual(outline.attrib["d"], "M0 0Q-18-15 0-33Q18-15 0 0")
            self.assertEqual(veins.attrib, {"d": "M0-3V-29M0-13L-7-20M0-19L6-24", "fill": "none", "stroke-width": "0.5"})
        for petal in petals:
            outline, vein = petal
            self.assertEqual(outline.attrib["d"], "M0 0Q-12-11 0-24Q12-11 0 0")
            self.assertEqual(vein.attrib, {"d": "M0-3V-21", "fill": "none", "stroke": "#68252F", "stroke-width": "0.7"})
        self.assertEqual(heart.attrib, {"cx": "0", "cy": "0", "r": "5", "fill": "#C9A45C"})
        self.assertEqual(dots.attrib["fill"], "#E8D19C")
        self.assertEqual([dot.attrib for dot in dots], [
            {"cx": "0", "cy": "-3", "r": "1.2", "transform": f"rotate({angle})"}
            for angle in range(0, 360, 60)
        ])

    def test_svg_definition_ids_are_unique_per_cell(self):
        composition = self.build(180, 205)
        ids = [
            element.attrib["id"]
            for day in (8, 12)
            for element in self.render(composition, day).find("defs")
        ]
        self.assertEqual(len(ids), 4)
        self.assertEqual(len(set(ids)), 4)


class StarryNightCompositionTests(SimpleTestCase):
    DIMENSIONS = (
        (180, 205), (130, 130), (150, 350), (240, 240),
        (420, 170), (480, 130), (130, 480),
    )

    def build(self, width, height):
        geometry = build_geometry(
            {"x": 0, "y": 0, "width": width, "height": height},
            CALENDAR_WIDTH,
            CALENDAR_HEIGHT,
        )
        return build_composition("starry_night", geometry)

    def render(self, composition):
        cell = {
            **composition["artwork"],
            "day_number": 12,
            "palette": PALETTES["midnight"],
            "composition": composition,
            "number": composition["number"],
        }
        with override("fr"):
            return ElementTree.fromstring(
                render_to_string("games/components/cell_face.html", {"cell": cell})
            )

    def test_reference_geometry(self):
        composition = self.build(180, 205)
        self.assertEqual(composition["frames"], [
            {**make_box(5, 5, 170, 195), "stroke_width": 1.5},
            {**make_box(10, 10, 160, 185), "stroke_width": 0.7},
        ])
        corners = composition["corners"]
        self.assertEqual(
            [(c["x"], c["y"], c["sx"], c["sy"], c["scale"]) for c in corners],
            [(17, 17, 1, 1, 1), (163, 17, -1, 1, 1),
             (17, 188, 1, -1, 1), (163, 188, -1, -1, 1)],
        )
        self.assertEqual(composition["moon"], {"x": 90, "y": 110, "scale": 1})
        self.assertEqual(composition["number"], {"x": 90, "y": 40, "size": 27})
        self.assertEqual(composition["constellations"], [])

    def test_all_formats_are_reproducible_and_proportional(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                composition = self.build(width, height)
                self.assertEqual(composition, self.build(width, height))
                self.assertEqual(composition, json.loads(json.dumps(composition)))
                self.assertEqual(composition["mode"], "full_face")
                self.assertFalse(composition["medallion"])
                scale = min(width, height) / 180
                for frame, margin, stroke in zip(composition["frames"], (5, 10), (1.5, 0.7)):
                    self.assertEqual(
                        frame,
                        {**inset_rectangle(width, height, margin * scale), "stroke_width": stroke * scale},
                    )
                inset = 17 * scale
                self.assertEqual(
                    [(c["x"], c["y"], c["scale"]) for c in composition["corners"]],
                    [(inset, inset, scale), (width - inset, inset, scale),
                     (inset, height - inset, scale), (width - inset, height - inset, scale)],
                )
                self.assertEqual(composition["number"], {"x": width / 2, "y": 40 * scale, "size": 27 * scale})
                moon = composition["moon"]
                self.assertEqual(moon["x"], width / 2)
                self.assertLessEqual(moon["scale"], scale)
                self.assertGreaterEqual(moon["scale"], 0.92 * scale)

    def test_decorations_stay_inside_the_frames_and_avoid_each_other(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                composition = self.build(width, height)
                inner = composition["frames"][1]
                safe_area = inset_rectangle(width, height, inner["x"] + inner["stroke_width"] / 2)
                lunar = moon_circle(composition["moon"])
                radius = lunar["radius"]
                self.assertTrue(box_is_inside(
                    make_box(lunar["x"] - radius, lunar["y"] - radius, 2 * radius, 2 * radius),
                    safe_area,
                ))
                reserved = [number_box(composition["number"])]
                for corner in composition["corners"]:
                    reserved.extend(corner_boxes(corner))
                for area in reserved:
                    self.assertTrue(box_is_inside(area, safe_area))
                    self.assertFalse(circle_overlaps_box(lunar, area))

                decorative_boxes = [constellation_box(c) for c in composition["constellations"]]
                self.assertGreater(len(composition["stars"]), 0)
                for star in composition["stars"]:
                    radius = 5 * star["scale"]
                    decorative_boxes.append(
                        make_box(star["x"] - radius, star["y"] - radius, 2 * radius, 2 * radius)
                    )
                for box in decorative_boxes:
                    self.assertTrue(box_is_inside(box, safe_area))
                    self.assertFalse(circle_overlaps_box(lunar, box))
                    self.assertFalse(any(boxes_overlap(box, area) for area in reserved))
                    reserved.append(box)

    def test_long_formats_place_constellations_on_both_sides_of_the_moon(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                composition = self.build(width, height)
                constellations = composition["constellations"]
                if 0.8 <= width / height <= 1.25:
                    self.assertEqual(constellations, [])
                    continue
                axis = "x" if width > height else "y"
                center = composition["moon"][axis]
                positions = [constellation[axis] for constellation in constellations]
                self.assertGreaterEqual(len(positions), 2)
                self.assertLess(min(positions), center)
                self.assertGreater(max(positions), center)
                self.assertGreater(len({str(c["points"]) for c in constellations}), 1)
        self.assertGreater(len(self.build(480, 130)["stars"]), len(self.build(180, 205)["stars"]))

    def test_constellation_bounds_include_rotation_and_stroke_positions(self):
        constellation = {
            "x": 100, "y": 60, "scale": 0.5, "rotation": 90,
            "points": [[10, 0], [0, 20]], "radius": 2,
        }
        box = constellation_box(constellation)
        for key, value in make_box(89, 59, 12, 7).items():
            self.assertAlmostEqual(box[key], value)

    def test_svg_reference_contains_the_validated_paths(self):
        svg = self.render(self.build(180, 205))
        self.assertEqual(svg[0].attrib, {"width": "180", "height": "205", "fill": "#182C43"})
        outer, inner = svg.findall("rect")[1:]
        for frame, attributes in (
            (outer, {"x": "5.0", "y": "5.0", "width": "170.0", "height": "195.0", "stroke-width": "1.5"}),
            (inner, {"x": "10.0", "y": "10.0", "width": "160.0", "height": "185.0", "stroke-width": "0.7"}),
        ):
            self.assertEqual(frame.attrib, {**attributes, "stroke": "#B99859", "fill": "none"})
        for corner in svg[3:7]:
            ornament, = corner
            self.assertEqual(ornament.attrib["fill"], "#B99859")
            paths = ornament.findall("path")
            self.assertEqual("".join(paths[0].attrib["d"].split()),
                             "M036C22300121810S365360M023Q2323230")
            self.assertEqual(len(paths), 5)
            self.assertEqual(len(ornament.findall("ellipse")), 6)
        moon = svg.find("./g[@class='lunar-group']")
        self.assertEqual(moon.attrib["transform"], "translate(90.0 110.0) scale(1.0)")
        outer_ring, inner_ring, crescent, engraving, constellation, stars = moon
        self.assertEqual(outer_ring.attrib, {
            "cx": "0", "cy": "0", "r": "49", "fill": "none", "stroke": "#B99859",
            "stroke-width": "0.7", "stroke-dasharray": "2 4",
        })
        self.assertEqual(inner_ring.attrib, {
            "cx": "0", "cy": "0", "r": "43", "fill": "none",
            "stroke": "#B99859", "stroke-width": "0.6",
        })
        self.assertEqual(crescent.attrib, {
            "d": "M8-37A38 38 0 1 0 30 27A35 35 0 0 1 8-37", "fill": "#E8D19C",
        })
        self.assertEqual(engraving.attrib, {
            "d": "M-19-17Q-32 12-6 29", "fill": "none", "stroke": "#B99859", "stroke-width": "0.8",
        })
        self.assertEqual(constellation.attrib, {
            "d": "M20-23L30-10L18 4L32 16", "fill": "none", "stroke": "#B99859", "stroke-width": "0.6",
        })
        self.assertEqual(stars.attrib["fill"], "#E8D19C")
        self.assertEqual([star.attrib for star in stars], [
            {"cx": str(x), "cy": str(y), "r": "1.8"}
            for x, y in ((20, -23), (30, -10), (18, 4), (32, 16))
        ])

    def test_adaptive_svg_has_valid_transforms_one_number_and_matte_colors(self):
        for width, height in self.DIMENSIONS:
            with self.subTest(width=width, height=height):
                composition = self.build(width, height)
                svg = self.render(composition)
                self.assertEqual(svg.attrib["viewBox"], f"0 0 {width} {height}")
                self.assertEqual(len(svg.findall("rect")), 3)
                self.assertFalse(any(
                    element.tag in {"linearGradient", "radialGradient", "filter"}
                    or "filter" in element.attrib for element in svg.iter()
                ))
                moon = composition["moon"]
                lunar_group = svg.find("./g[@class='lunar-group']")
                self.assertEqual(lunar_group.attrib["transform"],
                                 f'translate({moon["x"]} {moon["y"]}) scale({moon["scale"]})')
                groups = svg.findall("./g[@class='decorative-constellation']")
                self.assertEqual(len(groups), len(composition["constellations"]))
                for group, item in zip(groups, composition["constellations"]):
                    self.assertEqual(
                        group.attrib["transform"],
                        f'translate({item["x"]} {item["y"]}) rotate({item["rotation"]}) scale({item["scale"]})',
                    )
                    line = group.find("polyline")
                    self.assertEqual(line.attrib["points"], " ".join(f"{x},{y}" for x, y in item["points"]))
                    self.assertEqual(line.attrib["stroke"], "#B99859")
                    self.assertEqual(len(group.findall("./g/circle")), len(item["points"]))
                stars = svg[-1-len(composition["stars"]):-1]
                self.assertTrue(all(star.find("path").attrib["fill"] == "#E8D19C" for star in stars))
                number, = svg.iter("text")
                self.assertEqual(number.text, "12")
                self.assertEqual(float(number.attrib["x"]), width / 2)
                self.assertEqual(float(number.attrib["y"]), composition["number"]["y"])
                self.assertEqual(float(number.attrib["font-size"]), composition["number"]["size"])
                self.assertEqual(number.attrib["fill"], "#F0DFB9")
                self.assertEqual(number.attrib["text-anchor"], "middle")


class ForestCompositionTests(SimpleTestCase):

    def make_geometry(self, width, height):

        cell = {
            "x": 0,
            "y": 0,
            "width": width,
            "height": height,
        }

        return build_geometry(
            cell,
            board_width=1200,
            board_height=800,
        )

    def test_all_shapes(self):

        dimensions = [
            (130, 130),
            (150, 350),
            (240, 240),
            (420, 170),
            (480, 130),
            (130, 480),
        ]

        for width, height in dimensions:

            with self.subTest(
                width=width,
                height=height,
            ):

                geometry = self.make_geometry(
                    width,
                    height,
                )

                composition = build_forest_composition(
                    geometry
                )

                self.assertEqual(
                    composition["mode"],
                    "full_face",
                )

                self.assertGreater(
                    composition["tree"]["scale"],
                    0,
                )

                self.assertEqual(
                    len(composition["corners"]),
                    4,
                )

    def test_reproducible_composition(self):

        geometry = self.make_geometry(240, 300)

        first = build_forest_composition(geometry)
        second = build_forest_composition(geometry)

        self.assertEqual(first, second)

    def test_adapted_branches_leave_room_for_the_tree_and_gifts(self):
        for width, height in ((150, 190), (150, 350), (130, 292), (130, 480), (216, 130)):
            with self.subTest(width=width, height=height):
                geometry = self.make_geometry(width, height)
                composition = build_forest_composition(geometry)
                branches = composition["branches"]
                tree = composition["tree"]
                gifts = composition["gifts"]
                self.assertIsNotNone(gifts)
                self.assertEqual(gifts["x"], tree["x"])
                self.assertAlmostEqual(gifts["y"], tree["y"] + 70 * tree["scale"])
                self.assertAlmostEqual(gifts["scale"], 0.85 * tree["scale"])
                self.assertEqual(len(branches), 2)
                self.assertLess(branches[0]["x"], tree["x"])
                self.assertGreater(branches[1]["x"], tree["x"])

                safe_area = inset_rectangle(width, height, geometry["unit"] * 0.12)
                reserved = [
                    *(transform_box(bounds, **tree) for bounds in TREE_BOUNDS),
                    transform_box(GIFTS_BOUNDS, **gifts),
                    *map(floral_corner_box, composition["corners"]),
                ]
                for branch in branches:
                    box = botanical_branch_box(branch)
                    self.assertTrue(box_is_inside(box, safe_area))
                    self.assertFalse(any(boxes_overlap(box, area) for area in reserved))
                    reserved.append(box)

    def test_stars_avoid_reserved_area(self):

        reserved = make_box(
            60,
            60,
            100,
            100,
        )

        stars = place_stars(
            width=240,
            height=240,
            reserved_areas=[reserved],
            seed=2026,
        )

        self.assertGreater(len(stars), 0)

        for star in stars:

            radius = star["scale"] * 7

            star_box = make_box(
                star["x"] - radius,
                star["y"] - radius,
                radius * 2,
                radius * 2,
            )

            self.assertFalse(
                boxes_overlap(star_box, reserved)
            )

    def test_stars_do_not_overlap(self):

        stars = place_stars(
            width=240,
            height=240,
            reserved_areas=[],
            seed=2026,
        )

        for index, first in enumerate(stars):

            radius = first["scale"] * 7

            first_box = make_box(
                first["x"] - radius,
                first["y"] - radius,
                radius * 2,
                radius * 2,
            )

            for second in stars[index + 1:]:

                radius = second["scale"] * 7

                second_box = make_box(
                    second["x"] - radius,
                    second["y"] - radius,
                    radius * 2,
                    radius * 2,
                )

                self.assertFalse(
                    boxes_overlap(
                        first_box,
                        second_box,
                    )
                )


class BellsCompositionTests(SimpleTestCase):

    def make_geometry(self, width, height):

        return build_geometry(
            {
                "x": 0,
                "y": 0,
                "width": width,
                "height": height,
            },
            board_width=1200,
            board_height=800,
        )

    def test_all_shapes(self):

        dimensions = [
            (130, 130),
            (150, 350),
            (240, 240),
            (420, 170),
            (480, 130),
            (130, 480),
        ]

        for width, height in dimensions:

            with self.subTest(
                width=width,
                height=height,
            ):

                geometry = self.make_geometry(
                    width,
                    height,
                )

                composition = build_bells_composition(
                    geometry
                )

                self.assertEqual(
                    composition["mode"],
                    "full_face",
                )

                self.assertGreater(
                    composition["bells"]["scale"],
                    0,
                )

                self.assertEqual(
                    len(composition["corners"]),
                    4,
                )

    def test_reproducible_composition(self):

        geometry = self.make_geometry(240, 300)

        self.assertEqual(
            build_bells_composition(geometry),
            build_bells_composition(geometry),
        )

    def test_horizontal_branches(self):

        geometry = self.make_geometry(420, 170)

        composition = build_bells_composition(
            geometry
        )

        self.assertEqual(
            len(composition["branches"]),
            2,
        )
        self.assertEqual([branch["rotation"] for branch in composition["branches"]], [-25, 25])
        self.assert_branches_clear_of_corners_and_each_other(composition, geometry)

    def test_vertical_branch(self):

        geometry = self.make_geometry(170, 350)

        composition = build_bells_composition(
            geometry
        )

        self.assertEqual(
            len(composition["branches"]),
            1,
        )

        self.assertGreater(
            composition["branches"][0]["y"],
            composition["bells"]["y"],
        )
        self.assertEqual(composition["branches"][0]["rotation"], 90)
        self.assert_branches_clear_of_corners_and_each_other(composition, geometry)

    def assert_branches_clear_of_corners_and_each_other(self, composition, geometry):
        safe_area = inset_rectangle(
            geometry["width"], geometry["height"], geometry["unit"] * 0.12,
        )
        reserved = list(map(floral_corner_box, composition["corners"]))
        for branch in composition["branches"]:
            box = botanical_branch_box(branch)
            self.assertTrue(box_is_inside(box, safe_area))
            self.assertFalse(any(boxes_overlap(box, area) for area in reserved))
            reserved.append(box)

    def test_horizontal_branch_bounds_account_for_asymmetry_and_scale(self):
        box = botanical_branch_box({"x": 100, "y": 60, "rotation": 90, "scale": 0.5})
        # Une rotation à 90° place les baies les plus basses à gauche
        # et les pointes des feuilles les plus hautes à droite.
        self.assertAlmostEqual(box["x"], 100 - 51.25 * 0.5)
        self.assertAlmostEqual(box["x"] + box["width"], 100 + 55.4 * 0.5)
