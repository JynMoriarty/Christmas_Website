from ..decorations import make_box
from .scenes import scene_artwork


def build_gingerbread_house_composition(geometry):
    return scene_artwork(geometry, "gingerbread_house", make_box(-89, -68, 178, 133))
