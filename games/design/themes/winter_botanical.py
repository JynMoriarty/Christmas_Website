from ..decorations import box_is_inside, boxes_overlap, make_box, transform_box
from .paper import centered_artwork


# Inclut les contours, les feuilles et le bouquet de baies de engraved_sprig.html.
SPRIG_BOUNDS = make_box(-33, -17, 66, 34)


def _branch_positions(length, inset):
    span = length - 2 * inset
    intervals = max(1, round(span / 78))
    return [inset + index * span / intervals for index in range(intervals + 1)]


def build_winter_botanical_composition(geometry):
    composition = centered_artwork(geometry, "winter_botanical")
    scale = composition["scale"]
    width, height = geometry["width"], geometry["height"]
    inset = 6 * scale
    safe_area = make_box(inset, inset, width - 2 * inset, height - 2 * inset)
    occupied = [make_box(
        geometry["center_x"] - 51 * scale, geometry["center_y"] - 34 * scale,
        102 * scale, 68 * scale,
    )]
    sprigs = []
    for row, y in enumerate(_branch_positions(height / scale, 31)):
        for column, x in enumerate(_branch_positions(width / scale, 44)):
            variant = (row + column) % 4
            branch = {
                "x": x * scale,
                "y": y * scale,
                "scale": (0.95, 0.88, 0.83, 0.91)[variant] * scale,
                "rotation": (-17, 15, -10, 18)[variant],
                "sx": 1 if column % 2 == 0 else -1,
                "sy": 1 if row % 2 == 0 else -1,
            }
            box = transform_box(SPRIG_BOUNDS, **branch)
            if box_is_inside(box, safe_area) and not any(boxes_overlap(box, area) for area in occupied):
                occupied.append(box)
                sprigs.append(branch)
    return {**composition, "sprigs": sprigs}
