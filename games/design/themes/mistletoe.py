from ..decorations import make_box
from .traditional import traditional_artwork


def build_mistletoe_composition(geometry):
    return traditional_artwork(geometry, "mistletoe", make_box(-69, -61, 139, 127), medallion=True)
