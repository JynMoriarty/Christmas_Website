import random
from math import cos, radians, sin


def make_box(x, y, width, height):

    return {
        "x": x,
        "y": y,
        "width": width,
        "height": height,
    }


def boxes_overlap(first, second):

    return (
        first["x"] < second["x"] + second["width"]
        and first["x"] + first["width"] > second["x"]
        and first["y"] < second["y"] + second["height"]
        and first["y"] + first["height"] > second["y"]
    )


def box_is_inside(box, area):

    return (
        box["x"] >= area["x"]
        and box["y"] >= area["y"]
        and box["x"] + box["width"]
        <= area["x"] + area["width"]
        and box["y"] + box["height"]
        <= area["y"] + area["height"]
    )


def circle_overlaps_box(circle, box):
    x, y = circle["x"], circle["y"]
    closest_x = min(max(x, box["x"]), box["x"] + box["width"])
    closest_y = min(max(y, box["y"]), box["y"] + box["height"])
    return (x - closest_x)**2 + (y - closest_y)**2 < circle["radius"]**2


def transform_box(box, x, y, scale, *, rotation=0, sx=1, sy=1):
    angle = radians(rotation)
    cosine, sine = cos(angle), sin(angle)
    points = [
        (
            x + scale * (cosine * sx * px - sine * sy * py),
            y + scale * (sine * sx * px + cosine * sy * py),
        )
        for px in (box["x"], box["x"] + box["width"])
        for py in (box["y"], box["y"] + box["height"])
    ]
    xs, ys = zip(*points)
    return make_box(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))


# Bornes locales du motif floral, pétales et trait compris.
FLORAL_CORNER_BOUNDS = make_box(-1.25, -1.25, 43.25, 38.25)


def build_floral_corners(geometry):
    unit = geometry["unit"]
    inset = unit * 0.09
    return [
        {"x": x, "y": y, "sx": sx, "sy": sy, "scale": unit / 190}
        for y, sy in ((inset, 1), (geometry["height"] - inset, -1))
        for x, sx in ((inset, 1), (geometry["width"] - inset, -1))
    ]


def floral_corner_box(corner):
    return transform_box(FLORAL_CORNER_BOUNDS, **corner)


def _quadratic_extrema(start, control, end):
    extrema = [start, end]
    curvature = start - 2 * control + end
    if curvature:
        t = (start - control) / curvature
        if 0 < t < 1:
            extrema.append(start + t * (control - start))
    return extrema


def _branch_axis_bounds(a, b):
    # Projette les primitives de botanical_branch.html sur un axe.
    # Les cinq étages de feuilles ont la même forme, aux offsets -35 à 45.
    leaf_extrema = [0]
    for side in (-1, 1):
        tip = side * 17 * a - 19 * b
        leaf_extrema.extend(_quadratic_extrema(0, side * 20 * a - 4 * b, tip))
        leaf_extrema.extend(_quadratic_extrema(tip, side * 3 * a - 13 * b, 0))
        leaf_extrema.append(side * 14 * a - 15 * b)

    leaf_offsets = (-35 * b, 45 * b)
    leaf_low = min(leaf_extrema) + min(leaf_offsets) - 1.4
    leaf_high = max(leaf_extrema) + max(leaf_offsets) + 1.4

    # La marge des feuilles couvre leurs jonctions. Les baies incluent leur trait.
    stem_extent = 0.6 * abs(a) + 45 * abs(b)
    berry_offsets = (-32 * b, 48 * b)
    berry_extent = 4 * abs(a) + 3.25
    return (
        min(-stem_extent, leaf_low, min(berry_offsets) - berry_extent),
        max(stem_extent, leaf_high, max(berry_offsets) + berry_extent),
    )


def botanical_branch_box(branch):
    angle = radians(branch.get("rotation", 0))
    cosine, sine = cos(angle), sin(angle)
    left, right = _branch_axis_bounds(cosine, -sine)
    top, bottom = _branch_axis_bounds(sine, cosine)
    # Le reflet horizontal de la branche conserve ses bornes.
    scale = branch["scale"]
    return make_box(
        branch["x"] + left * scale,
        branch["y"] + top * scale,
        (right - left) * scale,
        (bottom - top) * scale,
    )


def place_branch(candidates, safe_area, reserved_areas):
    for branch in candidates:
        box = botanical_branch_box(branch)
        if box_is_inside(box, safe_area) and not any(
            boxes_overlap(box, area) for area in reserved_areas
        ):
            reserved_areas.append(box)
            return branch
    return None


def place_stars(
    width,
    height,
    reserved_areas,
    seed,
    count=24,
    *,
    reserved_circles=(),
):

    rng = random.Random(seed)

    unit = min(width, height)
    margin = unit * 0.12

    safe_area = make_box(
        margin,
        margin,
        width - margin * 2,
        height - margin * 2,
    )

    occupied = list(reserved_areas)

    stars = []

    for _ in range(count * 30):

        if len(stars) >= count:
            break

        scale = rng.uniform(0.35, 0.85) * unit / 180

        radius = scale * 7

        x = rng.uniform(margin, width - margin)
        y = rng.uniform(margin, height - margin)

        star_box = make_box(
            x - radius,
            y - radius,
            radius * 2,
            radius * 2,
        )

        if not box_is_inside(star_box, safe_area):
            continue

        if any(
            boxes_overlap(star_box, area)
            for area in occupied
        ):
            continue

        if any(circle_overlaps_box(circle, star_box) for circle in reserved_circles):
            continue

        stars.append({
            "x": round(x, 4),
            "y": round(y, 4),
            "scale": round(scale, 4),
        })

        occupied.append(star_box)

    return stars
