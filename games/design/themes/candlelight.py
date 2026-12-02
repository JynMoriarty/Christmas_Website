from ..decorations import make_box
from .traditional import traditional_artwork


def build_candlelight_composition(geometry):
    return traditional_artwork(geometry, "candlelight", make_box(-73, -75, 146, 146))
