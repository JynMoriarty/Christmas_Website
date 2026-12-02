from ..decorations import circle_overlaps_box, make_box, place_stars
from .paper import centered_artwork


def build_snowflakes_composition(geometry):
    composition = centered_artwork(geometry, "snowflakes")
    scale = composition["scale"]
    width, height = geometry["width"], geometry["height"]
    columns = int(width / (54 * scale))
    rows = int(height / (54 * scale))
    tile_width, tile_height = width / columns, height / rows
    reserved = {"x": geometry["center_x"], "y": geometry["center_y"], "radius": 41 * scale}
    flakes = []
    occupied = []

    for row in range(rows):
        for column in range(columns):
            variant = (row * 2 + column) % 4
            x = tile_width * (column + 0.5) + (-3, 4, 2, -4)[variant] * scale
            y = tile_height * (row + 0.5) + (2, -4, 3, -2)[variant] * scale
            flake_scale = (0.90, 0.69, 0.82, 0.58)[variant] * scale
            radius = 20 * flake_scale
            box = make_box(x - radius, y - radius, 2 * radius, 2 * radius)
            if circle_overlaps_box(reserved, box):
                continue
            occupied.append(box)
            flakes.append({"x": x, "y": y, "scale": flake_scale, "rotation": (0, 17, 34, 8)[variant]})

    dust = place_stars(
        width, height, occupied, f"snow-{width}-{height}", count=rows + columns + 4,
        reserved_circles=(reserved,),
    )
    return {**composition, "flakes": flakes, "dust": dust}
