from math import floor

from .paper import centered_artwork


def _crosses(pattern):
    center = (len(pattern) - 1) / 2
    return [
        {"x": (column - center) * 3.5, "y": (row - center) * 3.5}
        for row, line in enumerate(pattern)
        for column, mark in enumerate(line)
        if mark == "x"
    ]


def build_christmas_embroidery_composition(geometry):
    composition = centered_artwork(geometry, "christmas_embroidery")
    scale = composition["scale"]
    width = geometry["width"] / scale
    height = geometry["height"] / scale
    count = floor((width - 44) / 42) + 1
    positions = [(index - (count - 1) / 2) * 42 for index in range(count)]
    outer_row = height / 2 - 23
    # Le filet intérieur de chaque bande reste au-delà de la pointe du losange.
    offsets = [outer_row - 51 * index for index in range(floor((outer_row - 58) / 51) + 1)]

    return {
        **composition,
        "snow_stitches": _crosses((
            "x..x..x", ".x.x.x.", "..xxx..", "xxxxxxx", "..xxx..", ".x.x.x.", "x..x..x",
        )),
        "star_stitches": _crosses(("..x..", ".x.x.", "x.x.x", ".x.x.", "..x..")),
        "rows": [
            {"y": side * offset, "spread": width / 2 - 12, "positions": positions, "alternate": index % 2}
            for index, offset in enumerate(offsets)
            for side in (-1, 1)
        ],
        "edge_stitches": [
            {"x": side * 45 * (1 - index / 12), "y": 35 * index / 12}
            for side in (-1, 1)
            for index in range(1, 12)
        ],
    }
