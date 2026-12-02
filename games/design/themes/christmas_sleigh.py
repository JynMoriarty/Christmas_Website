from ..decorations import make_box
from .scenes import scene_artwork


def build_christmas_sleigh_composition(geometry):
    return scene_artwork(geometry, "christmas_sleigh", make_box(-94, -76, 188, 135))
