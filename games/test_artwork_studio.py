from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .artwork_studio import FORMATS, studio_cells
from .design.constants import THEMES


class StudioGeometryTests(SimpleTestCase):
    def test_all_themes_in_all_formats(self):
        for width, height in FORMATS.values():
            cells = studio_cells(width, height)
            self.assertEqual(len(cells), 24)
            self.assertEqual({c['theme'] for c in cells}, set(THEMES))
            self.assertEqual(cells, studio_cells(width, height))
            self.assertTrue(all(c['width'] == width and c['height'] == height for c in cells))


class StudioAccessTests(TestCase):
    def test_staff_only_and_read_only(self):
        url = reverse('games:artwork_studio')
        self.assertEqual(self.client.get(url).status_code, 302)
        user = get_user_model().objects.create_user(email='studio@example.invalid', nickname='Studio', password='Test123!')
        self.client.force_login(user)
        self.assertEqual(self.client.get(url).status_code, 302)
        user.is_staff = True
        user.save(update_fields=['is_staff'])
        response = self.client.get(url, {'format': 'invalid'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['selected'], 'standard')
        self.assertContains(response, 'data-studio-theme=', count=24)
        self.assertEqual(self.client.post(url).status_code, 405)


class StudioArtworkTests(SimpleTestCase):
    def test_new_artwork_all_formats(self):
        from xml.etree import ElementTree as ET
        from .templatetags.studio_faces import studio_face
        ns = {'s': 'http://www.w3.org/2000/svg'}
        for width, height in FORMATS.values():
            for cell in studio_cells(width, height):
                with self.subTest(theme=cell['theme'], size=(width, height)):
                    svg = studio_face(cell)
                    self.assertEqual(svg, studio_face(cell))
                    root = ET.fromstring(svg)
                    numbers = root.findall('.//s:text[@class="studio-day-number"]', ns)
                    self.assertEqual(len(numbers), 1)
                    self.assertEqual(numbers[0].text, str(cell['day_number']))
                    self.assertFalse(any('id' in node.attrib for node in root.iter()))
                    self.assertEqual(list(map(float, root.attrib['viewBox'].split())), [0, 0, width, height])
