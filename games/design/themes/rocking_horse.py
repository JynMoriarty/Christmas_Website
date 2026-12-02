from ..decorations import make_box
from .scenes import scene_artwork


def build_rocking_horse_composition(geometry):
    return scene_artwork(geometry, "rocking_horse", make_box(-87, -77, 174, 150))
