from ..decorations import make_box
from .traditional import traditional_artwork


def build_nutcracker_composition(geometry):
    return traditional_artwork(geometry, "nutcracker", make_box(-42, -77, 87, 156))
