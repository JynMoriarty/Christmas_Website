from ..decorations import make_box
from .traditional import traditional_artwork


def build_christmas_wreath_composition(geometry):
    composition = traditional_artwork(
        geometry, "christmas_wreath", make_box(-72, -72, 144, 158), encircled=True, framed=True,
    )
    return {**composition, "angles": list(range(0, 360, 24))}
