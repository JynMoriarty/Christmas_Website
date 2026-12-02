from ..decorations import make_box
from .traditional import traditional_artwork


def build_pine_cones_composition(geometry):
    composition = traditional_artwork(geometry, "pine_cones", make_box(-82, -63, 166, 134), framed=True)
    scales = [
        {"y": y, "x": (index - (count - 1) / 2) * 9, "size": size}
        for y, count, size in ((-30, 2, 0.78), (-20, 4, 0.88), (-10, 5, 1), (0, 5, 1),
                               (10, 4, 1), (20, 3, 0.93), (28, 2, 0.82), (34, 1, 0.64))
        for index in range(count)
    ]
    return {**composition, "cone_scales": scales}
