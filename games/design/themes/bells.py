from ..decorations import (
    botanical_branch_box,
    build_floral_corners,
    floral_corner_box,
    make_box,
    place_branch,
    place_stars,
    transform_box,
)


# Emprises locales des cloches avant rotation et du ruban, traits compris.
BELL_BOUNDS = make_box(-32, -34, 64, 78)
RIBBON_BOUNDS = make_box(-49, -53, 98, 55)


def build_bells_composition(geometry):

    width = geometry["width"]
    height = geometry["height"]
    unit = geometry["unit"]

    ratio = width / height

    wide = ratio > 1.25
    tall = ratio < 0.80

    safe_area = make_box(
        unit * 0.12,
        unit * 0.12,
        width - unit * 0.24,
        height - unit * 0.24,
    )

    # ==================================
    # NUMÉRO
    # ==================================

    number = {
        "x": width / 2,
        "y": unit * 0.18,
        "size": unit * 0.15,
    }

    number_box = make_box(
        number["x"] - unit * 0.14,
        number["y"] - unit * 0.10,
        unit * 0.28,
        unit * 0.20,
    )

    reserved = [number_box]

    # ==================================
    # GROUPE PRINCIPAL : CLOCHES + RUBAN
    # ==================================

    bells_scale = min(
        unit / 165,
        height * 0.48 / 125,
    )

    bells = {
        "x": width / 2,
        "y": height * 0.55,
        "scale": bells_scale,
    }

    bells_boxes = [
        transform_box(
            BELL_BOUNDS,
            bells["x"] + side * 27 * bells_scale,
            bells["y"],
            bells_scale,
            rotation=side * 20,
        )
        for side in (-1, 1)
    ]
    reserved.extend(bells_boxes)
    reserved.append(transform_box(RIBBON_BOUNDS, **bells))

    # ==================================
    # ORNEMENTS FLORAUX
    # ==================================

    corners = build_floral_corners(geometry)
    reserved.extend(map(floral_corner_box, corners))

    # ==================================
    # BRANCHES BOTANIQUES
    # ==================================

    branches = []

    branch_scale = unit / 230

    if wide:
        positions = (
            (0.19, 0.55, 1),
            (0.20, 0.49, 1),
            (0.22, 0.53, 1),
            (0.22, 0.52, 0.8),
            (0.21, 0.49, 0.65),
        )
        for side in (-1, 1):
            candidates = (
                {
                    "x": width * (inset if side == -1 else 1 - inset),
                    "y": height * row,
                    "rotation": side * 25,
                    "scale": branch_scale * scale_factor,
                }
                for inset, row, scale_factor in positions
            )
            branch = place_branch(candidates, safe_area, reserved)
            if branch:
                branches.append(branch)

    elif tall:
        bells_bottom = max(box["y"] + box["height"] for box in bells_boxes)
        branch_top = botanical_branch_box(
            {"x": 0, "y": 0, "rotation": 90, "scale": branch_scale}
        )["y"]
        candidates = (
            {
                "x": width / 2,
                "y": bells_bottom + unit * gap - branch_top * scale_factor,
                "rotation": 90,
                "scale": branch_scale * scale_factor,
            }
            for gap, scale_factor in ((0.06, 1), (0.025, 1), (0.025, 0.75))
        )
        branch = place_branch(candidates, safe_area, reserved)
        if branch:
            branches.append(branch)

    # ==================================
    # ÉTOILES GRAVÉES
    # ==================================

    star_count = min(
        45,
        round(width * height / unit**2 * 14),
    )

    stars = place_stars(
        width=width,
        height=height,
        reserved_areas=reserved,
        seed=f"bells:{width}:{height}",
        count=star_count,
    )

    return {
        "template": "games/components/artwork/bells.html",
        "mode": "full_face",
        "frame": "floral",

        "artwork": {
            "x": 0,
            "y": 0,
            "width": width,
            "height": height,
        },

        "number": number,
        "medallion": False,

        "bells": bells,
        "corners": corners,
        "branches": branches,
        "stars": stars,
    }
