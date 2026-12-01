def classify_shape(width, height):

    if width <= 0 or height <= 0:
        raise ValueError(
            "Les dimensions doivent être positives."
        )

    ratio = width / height

    if ratio >= 2:
        return "panoramic"

    if ratio > 1.25:
        return "horizontal"

    if ratio <= 0.5:
        return "tall"

    if ratio < 0.8:
        return "vertical"

    return "square"


def inset_rectangle(width, height, inset):

    if inset < 0 or inset * 2 >= min(width, height):
        raise ValueError("Marge intérieure invalide.")

    return {
        "x": inset,
        "y": inset,
        "width": width - inset * 2,
        "height": height - inset * 2,
    }


def build_geometry(cell, board_width, board_height):

    width = cell["width"]
    height = cell["height"]

    x = cell["x"]
    y = cell["y"]

    shape = classify_shape(width, height)

    if board_width <= 0 or board_height <= 0:
        raise ValueError("Dimensions du plateau invalides.")

    if (
        x < 0
        or y < 0
        or x + width > board_width
        or y + height > board_height
    ):
        raise ValueError("La case dépasse du plateau.")

    unit = min(width, height)

    return {
        "width": width,
        "height": height,
        "unit": unit,

        "shape": shape,
        "ratio": width / height,

        "center_x": width / 2,
        "center_y": height / 2,

        "position": {
            "left": x / board_width * 100,
            "top": y / board_height * 100,
            "width": width / board_width * 100,
            "height": height / board_height * 100,
        },

        "safe_area": inset_rectangle(
            width, height, unit * 0.08
        ),

        "content_area": inset_rectangle(
            width, height, unit * 0.15
        ),

        "detail_stroke": unit * 0.005,
        "standard_stroke": unit * 0.01,
        "strong_stroke": unit * 0.02,
    }