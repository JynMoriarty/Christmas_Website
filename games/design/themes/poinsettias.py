from math import hypot
from random import Random

from ..decorations import boxes_overlap, make_box, place_stars


REFERENCE_FLOWERS = (
    (25, 30, 1.0, -10),
    (155, 25, 0.8, 20),
    (35, 167, 1.2, 15),
    (150, 175, 1.0, -15),
    (90, 63, 0.65, 30),
)

# Les feuilles atteignent 33 unités. La marge inclut leur contour.
FLOWER_RADIUS = 34.2


def flower_box(flower):
    radius = FLOWER_RADIUS * flower["scale"]
    return make_box(flower["x"] - radius, flower["y"] - radius, 2 * radius, 2 * radius)


def _clearance(flower, others):
    return min(
        hypot(flower["x"] - other["x"], flower["y"] - other["y"])
        / (FLOWER_RADIUS * (flower["scale"] + other["scale"]))
        for other in others
    )


def _arrange_flowers(width, height, scale, medallion_box):
    if 0.8 <= width / height <= 1.25:
        return [
            {
                "x": x * width / 180,
                "y": y * height / 205,
                "scale": size * scale,
                "rotation": rotation,
            }
            for x, y, size, rotation in REFERENCE_FLOWERS
        ]

    unit = min(width, height)
    # Les quatre fleurs d'angle restent ancrées aux bords de la case.
    flowers = [
        {
            "x": x * unit / 180 + (width - unit if x > 90 else 0),
            "y": y * unit / 205 + (height - unit if y > 102.5 else 0),
            "scale": size * scale,
            "rotation": rotation,
        }
        for x, y, size, rotation in REFERENCE_FLOWERS[:4]
    ]

    rng = Random(f"poinsettias:{width}:{height}")
    inset = unit * 0.13
    target_count = round(4.6 * width * height / unit**2)
    for _ in range(target_count - len(flowers)):
        size = rng.uniform(0.66, 1.16) * scale
        rotation = rng.randrange(-30, 31)
        candidates = (
            {
                "x": rng.uniform(inset, width - inset),
                "y": rng.uniform(inset, height - inset),
                "scale": size,
                "rotation": rotation,
            }
            for _ in range(36)
        )
        available = (
            (_clearance(flower, flowers), flower)
            for flower in candidates
            if not boxes_overlap(flower_box(flower), medallion_box)
        )
        clearance, flower = max(available, key=lambda choice: choice[0], default=(0, None))
        # Les pointes peuvent se frôler. Les cœurs restent bien séparés.
        if clearance >= 0.85:
            flowers.append(flower)

    return flowers


def _visible_area(box, width, height):
    visible_width = min(width, box["x"] + box["width"]) - max(0, box["x"])
    visible_height = min(height, box["y"] + box["height"]) - max(0, box["y"])
    return visible_width * visible_height


def build_poinsettias_composition(geometry):
    width, height = geometry["width"], geometry["height"]
    unit = geometry["unit"]
    scale = unit / 180
    center_x, center_y = geometry["center_x"], geometry["center_y"]
    outer = {"rx": 30 * scale, "ry": 25 * scale, "stroke_width": 1.7 * scale}
    medallion = {
        "outer": outer,
        "inner": {"rx": 26 * scale, "ry": 21 * scale, "stroke_width": 0.7 * scale},
    }
    rx = outer["rx"] + outer["stroke_width"] / 2
    ry = outer["ry"] + outer["stroke_width"] / 2
    medallion_box = make_box(center_x - rx, center_y - ry, 2 * rx, 2 * ry)

    flowers = _arrange_flowers(width, height, scale, medallion_box)
    reserved = [medallion_box, *(flower_box(flower) for flower in flowers)]
    free_area = width * height - sum(_visible_area(box, width, height) for box in reserved)
    stars = place_stars(
        width,
        height,
        reserved,
        seed=f"poinsettias:stars:{width}:{height}",
        count=max(4, round(30 * free_area / unit**2)),
    )

    return {
        "template": "games/components/artwork/poinsettias.html",
        "mode": "full_face",
        "frame": "none",
        "artwork": {"x": 0, "y": 0, "width": width, "height": height},
        "number": {"x": center_x, "y": center_y, "size": 28 * scale},
        "medallion": medallion,
        "flowers": flowers,
        "stars": stars,
    }
