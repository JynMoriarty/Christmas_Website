from ..decorations import make_box
from .traditional import traditional_artwork


def build_christmas_ornaments_composition(geometry):
    return traditional_artwork(geometry, "christmas_ornaments", make_box(-89, -64, 178, 133), number_below=True)
