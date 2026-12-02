import re
from xml.etree import ElementTree

from django.test import SimpleTestCase

from .artwork_studio import FORMATS, studio_cells
from .design.constants import THEMES
from .studio_artwork import ARTWORK, render_artwork


SVG = {"svg": "http://www.w3.org/2000/svg"}


class StudioArtisticCollectionTests(SimpleTestCase):
    def test_every_theme_in_every_format(self):
        self.assertEqual(set(ARTWORK), set(THEMES))
        for width, height in FORMATS.values():
            document_ids = set()
            for cell in studio_cells(width, height):
                theme = cell["theme"]
                with self.subTest(theme=theme, size=(width, height)):
                    svg = render_artwork(cell, "gallery")
                    self.assertEqual(svg, render_artwork(cell, "gallery"))
                    root = ElementTree.fromstring(svg)
                    self.assertEqual(list(map(float, root.get("viewBox").split())), [0, 0, width, height])
                    self.assertEqual(root.get("data-artwork-theme"), theme)

                    numbers = root.findall('.//svg:text[@class="studio-day-number"]', SVG)
                    self.assertEqual([node.text for node in numbers], [str(cell["day_number"])])
                    self.assertFalse(any(root.findall(f".//svg:{tag}", SVG) for tag in ("image", "foreignObject", "script")))

                    nodes = list(root.iter())
                    identifiers = [node.get("id") for node in nodes if "id" in node.attrib]
                    prefix = f"studio-art-gallery-{cell['day_number']}-{theme.replace('_', '-')}-"
                    self.assertTrue(identifiers)
                    self.assertTrue(all(identifier.startswith(prefix) for identifier in identifiers))
                    self.assertEqual(len(identifiers), len(set(identifiers)))
                    self.assertFalse(document_ids.intersection(identifiers))
                    document_ids.update(identifiers)

                    references = set(re.findall(r"url\(#([^)]+)\)", svg))
                    for node in nodes:
                        if "href" in node.attrib:
                            self.assertTrue(node.attrib["href"].startswith("#"))
                            references.add(node.attrib["href"][1:])
                    self.assertTrue(references)
                    self.assertEqual(references - set(identifiers), set())

    def test_extreme_formats_recompose_the_art_without_stretching_the_subject(self):
        size = 130
        square = studio_cells(size, size)
        for extreme in (FORMATS["tall"], FORMATS["panoramic"]):
            for original, adapted in zip(square, studio_cells(*extreme), strict=True):
                with self.subTest(theme=original["theme"], size=extreme):
                    first = ElementTree.fromstring(render_artwork(original, "gallery"))
                    second = ElementTree.fromstring(render_artwork(adapted, "gallery"))
                    subject = './/svg:g[@data-artwork-subject]'
                    inscription = './/svg:g[@data-artwork-inscription]'
                    self.assertEqual(first.find(subject, SVG).get("transform").split()[-1], "scale(0.65)")
                    self.assertEqual(second.find(subject, SVG).get("transform").split()[-1], "scale(0.65)")
                    self.assertNotEqual(first.find(inscription, SVG).get("transform"), second.find(inscription, SVG).get("transform"))
                    self.assertTrue(second.findall("./svg:use", SVG))
