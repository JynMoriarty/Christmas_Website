from ..decorations import make_box
from .scenes import scene_artwork


def build_winter_reindeer_composition(geometry):
    return scene_artwork(geometry, "winter_reindeer", make_box(-93, -80, 186, 152))
