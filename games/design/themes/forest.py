from ..decorations import (
    box_is_inside,
    build_floral_corners,
    floral_corner_box,
    make_box,
    place_branch,
    place_stars,
    transform_box,
)


# La silhouette s'élargit dans le bas. Deux zones préservent l'espace
# latéral au niveau des branches.
TREE_BOUNDS = (
    make_box(-44, -75, 88, 113),
    make_box(-51, 38, 102, 28),
)
GIFTS_BOUNDS = make_box(-45, -24, 88, 42)


def build_forest_composition(geometry):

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

    # ==================================
    # SAPIN ORIGINAL
    # ==================================

    tree_scale = min(
        unit / 190,
        height * 0.50 / 165,
    )

    tree = {
        "x": width / 2,
        "y": height * 0.51,
        "scale": tree_scale,
    }

    reserved = [
        number_box,
        *(transform_box(bounds, **tree) for bounds in TREE_BOUNDS),
    ]

    # ==================================
    # ORNEMENTS DES COINS
    # ==================================

    corners = build_floral_corners(geometry)
    reserved.extend(map(floral_corner_box, corners))

    # ==================================
    # CADEAUX AU PIED DU SAPIN
    # ==================================

    gift_scale = tree["scale"] * 0.85

    gifts = {
        "x": tree["x"],

        "y": tree["y"] + 70 * tree["scale"],

        "scale": gift_scale,
    }

    gift_box = transform_box(GIFTS_BOUNDS, **gifts)

    if box_is_inside(gift_box, safe_area):

        reserved.append(gift_box)

    else:

        gifts = None

    # ==================================
    # BRANCHES BOTANIQUES
    # ==================================

    branches = []

    if wide or tall:

        branch_scale = unit / 180

        if tall:
            branch_scale *= 0.65

        positions = (
            (0.19, 0.53, 1),
            (0.19, 0.45, 1),
            (0.22, 0.45, 0.85),
            (0.20, 0.57, 0.75),
            (0.23, 0.51, 0.70),
        )

        for direction in (1, -1):
            candidates = (
                {
                    "x": width * (inset if direction == 1 else 1 - inset),
                    "y": height * row,
                    "scale": branch_scale * scale_factor,
                    "direction": direction,
                }
                for inset, row, scale_factor in positions
            )
            branch = place_branch(candidates, safe_area, reserved)
            if branch:
                branches.append(branch)

    # ==================================
    # ÉTOILES DANS LES ESPACES LIBRES
    # ==================================

    star_count = min(
        60,
        round(width * height / unit**2 * 18),
    )

    stars = place_stars(
        width=width,
        height=height,
        reserved_areas=reserved,
        seed=f"forest:{width}:{height}",
        count=star_count,
    )

    return {
        "template": "games/components/artwork/forest.html",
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

        "tree": tree,
        "corners": corners,
        "gifts": gifts,
        "branches": branches,
        "stars": stars,
    }
