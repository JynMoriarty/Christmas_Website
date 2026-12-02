from ..decorations import boxes_overlap, make_box, transform_box
from .traditional import traditional_artwork


def scene_artwork(geometry, theme, bounds):
    composition = traditional_artwork(geometry, theme, bounds)
    ratio = geometry["ratio"]
    scale = composition["scale"]
    width, height = geometry["width"], geometry["height"]
    if ratio <= 0.5:
        positions = ((width / 2, height * 0.16), (width / 2, height * 0.84))
    elif ratio >= 2.6:
        positions = ((composition["number"]["x"], height * 0.23),
                     (composition["number"]["x"], height * 0.77))
    else:
        return composition

    reserved = [transform_box(bounds, **composition["scene"]), composition["number_zone"]]
    ornaments = []
    ornament_boxes = []
    for x, y in positions:
        box = make_box(x - 25 * scale, y - 6 * scale, 50 * scale, 12 * scale)
        if not any(boxes_overlap(box, area) for area in reserved):
            ornaments.append({"x": x, "y": y})
            ornament_boxes.append(box)

    motes = []
    for mote in composition["motes"]:
        radius = 5 * mote["scale"]
        box = make_box(mote["x"] - radius, mote["y"] - radius, 2 * radius, 2 * radius)
        if not any(boxes_overlap(box, ornament) for ornament in ornament_boxes):
            motes.append(mote)
    return {**composition, "motes": motes, "ornaments": ornaments}


def landscape_artwork(geometry, theme):
    ratio = geometry["ratio"]
    extensions = 2 if ratio >= 2.6 else int(ratio >= 1.5)
    half_width = 90 + 33 * extensions
    composition = scene_artwork(geometry, theme, make_box(-half_width, -68, 2 * half_width, 134))
    return {
        **composition,
        "extensions": [
            {"x": side * (108 + 32 * index), "outer": index == 1}
            for side in (-1, 1)
            for index in range(extensions)
        ],
        "half_width": half_width - 1,
    }
