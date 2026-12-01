from math import cos, pi, radians, sin

from ..decorations import (
    box_is_inside,
    boxes_overlap,
    circle_overlaps_box,
    make_box,
    place_stars,
    transform_box,
)
from ..geometry import inset_rectangle


# L'anneau extérieur et son demi-trait entourent le croissant, sa courbe
# décorative et les quatre étoiles intérieures.
MOON_RADIUS = 49.35

# Emprises locales de l'ornement partagé. Les feuilles les plus à droite
# restent près du sommet, tandis que la tige principale descend le long du bord.
CORNER_PARTS = (
    make_box(-1.25, -1.25, 43.25, 16.25),
    make_box(-1.25, 15, 24.75, 22),
)

CONSTELLATIONS = (
    ((-33, 7), (-18, -14), (0, -4), (15, 17), (32, -8)),
    ((-30, -12), (-12, 5), (8, -7), (22, 13), (34, 2)),
    ((-25, 12), (-14, -8), (5, -17), (19, 0), (32, -10)),
)


def corner_boxes(corner):
    return [transform_box(part, **corner) for part in CORNER_PARTS]


def number_box(number):
    # Une réserve pour deux chiffres en Georgia et leur hauteur de ligne.
    x, y, size = number["x"], number["y"], number["size"]
    return make_box(x - 0.7 * size, y - 0.6 * size, 1.4 * size, 1.2 * size)


def moon_circle(moon):
    return {"x": moon["x"], "y": moon["y"], "radius": MOON_RADIUS * moon["scale"]}


def constellation_box(constellation):
    angle = radians(constellation["rotation"])
    cosine, sine = cos(angle), sin(angle)
    xs = [x * cosine - y * sine for x, y in constellation["points"]]
    ys = [x * sine + y * cosine for x, y in constellation["points"]]
    # Les disques aux sommets couvrent aussi l'épaisseur des segments arrondis.
    radius = constellation["radius"]
    scale = constellation["scale"]
    return make_box(
        constellation["x"] + (min(xs) - radius) * scale,
        constellation["y"] + (min(ys) - radius) * scale,
        (max(xs) - min(xs) + 2 * radius) * scale,
        (max(ys) - min(ys) + 2 * radius) * scale,
    )


def _position_moon(x, center_y, scale, inside_frame, number_area, corners):
    preferred_y = center_y + 7.5 * scale
    number_bottom = number_area["y"] + number_area["height"]
    for size in (scale, 0.96 * scale, 0.92 * scale):
        radius = MOON_RADIUS * size
        first_y = number_bottom + 4 * scale + radius
        last_y = inside_frame["y"] + inside_frame["height"] - radius
        y = min(last_y, max(first_y, preferred_y))
        for candidate in (y, first_y):
            if not first_y <= candidate <= last_y:
                continue
            moon = {"x": x, "y": candidate, "scale": size}
            if not any(circle_overlaps_box(moon_circle(moon), area) for area in corners):
                return moon
    raise ValueError("Espace insuffisant pour le groupe lunaire.")


def _place_constellations(geometry, scale, inside_frame, number_area, lunar_area, reserved):
    width, height = geometry["width"], geometry["height"]
    unit = geometry["unit"]
    spread_horizontally = geometry["ratio"] > 1.25
    if spread_horizontally:
        spans = (
            (inside_frame["x"], lunar_area["x"] - lunar_area["radius"]),
            (lunar_area["x"] + lunar_area["radius"], inside_frame["x"] + inside_frame["width"]),
        )
        cross_positions = (height * 0.49, height * 0.61, height * 0.37)
    elif geometry["ratio"] < 0.8:
        spans = (
            (number_area["y"] + number_area["height"], lunar_area["y"] - lunar_area["radius"]),
            (lunar_area["y"] + lunar_area["radius"], inside_frame["y"] + inside_frame["height"]),
        )
        cross_positions = (width * 0.5, width * 0.57, width * 0.43)
    else:
        return []

    constellations = []
    for start, end in spans:
        slots = 2 if end - start >= 0.95 * unit else 1
        for index in range(slots):
            along = start + (end - start) * (index + 0.5) / slots
            variant = len(constellations) % len(CONSTELLATIONS)
            for candidate in _constellation_candidates(
                along, cross_positions, spread_horizontally, scale, variant,
            ):
                box = constellation_box(candidate)
                if (
                    box_is_inside(box, inside_frame)
                    and not circle_overlaps_box(lunar_area, box)
                    and not any(boxes_overlap(box, area) for area in reserved)
                ):
                    constellations.append(candidate)
                    reserved.append(box)
                    break
    return constellations


def _constellation_candidates(along, cross_positions, horizontal, scale, variant):
    points = [list(point) for point in CONSTELLATIONS[variant]]
    positions = cross_positions[variant:] + cross_positions[:variant]
    for factor in (0.88, 0.72, 0.58):
        for cross in positions:
            x, y = (along, cross) if horizontal else (cross, along)
            yield {
                "x": x,
                "y": y,
                "scale": factor * scale,
                "rotation": (-13, 12, -6)[variant],
                "points": points,
                "radius": (1.8, 1.9, 2)[variant],
            }


def build_starry_night_composition(geometry):
    width, height = geometry["width"], geometry["height"]
    unit = geometry["unit"]
    scale = unit / 180
    center_x, center_y = geometry["center_x"], geometry["center_y"]
    frames = [
        {**inset_rectangle(width, height, margin * scale), "stroke_width": stroke * scale}
        for margin, stroke in ((5, 1.5), (10, 0.7))
    ]
    inside_frame = inset_rectangle(width, height, (10 + 0.35) * scale)
    inset = 17 * scale
    corners = [
        {"x": x, "y": y, "sx": sx, "sy": sy, "scale": scale}
        for y, sy in ((inset, 1), (height - inset, -1))
        for x, sx in ((inset, 1), (width - inset, -1))
    ]
    floral_areas = [area for corner in corners for area in corner_boxes(corner)]
    number = {"x": center_x, "y": 40 * scale, "size": 27 * scale}
    number_area = number_box(number)
    moon = _position_moon(center_x, center_y, scale, inside_frame, number_area, floral_areas)
    lunar_area = moon_circle(moon)
    reserved = [number_area, *floral_areas]
    constellations = _place_constellations(
        geometry, scale, inside_frame, number_area, lunar_area, reserved,
    )

    # La marge est celle du générateur d'étoiles. Les emprises réservées
    # donnent une estimation prudente de la surface disponible.
    free_area = (width - 0.24 * unit) * (height - 0.24 * unit)
    free_area -= pi * lunar_area["radius"]**2
    free_area -= sum(box["width"] * box["height"] for box in reserved)
    stars = place_stars(
        width,
        height,
        reserved,
        seed=f"starry_night:{width}:{height}",
        count=max(6, min(84, round(48 * free_area / unit**2))),
        reserved_circles=(lunar_area,),
    )
    return {
        "template": "games/components/artwork/starry_night.html",
        "mode": "full_face",
        "frame": "celestial",
        "artwork": {"x": 0, "y": 0, "width": width, "height": height},
        "number": number,
        "medallion": False,
        "frames": frames,
        "corners": corners,
        "moon": moon,
        "constellations": constellations,
        "stars": stars,
    }
