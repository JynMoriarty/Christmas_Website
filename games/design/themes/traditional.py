from ..decorations import make_box, place_stars, transform_box
from ..geometry import inset_rectangle
from .paper import centered_artwork


def traditional_artwork(geometry, theme, bounds, *, encircled=False, number_below=False,
                        medallion=False, framed=False):
    composition = centered_artwork(geometry, theme)
    scale = composition["scale"]
    width, height = geometry["width"], geometry["height"]
    margin, gap = 11 * scale, 6 * scale
    safe_area = inset_rectangle(width, height, margin)
    number = composition["number"]
    concentric = encircled and geometry["ratio"] <= 1.25
    note_height = (64 if medallion else 47) * scale
    note_width = (94 if medallion else 71) * scale

    if concentric:
        scene_x, scene_y = geometry["center_x"], geometry["center_y"]
        scene_scale = min(
            1.16 * scale,
            safe_area["width"] / bounds["width"],
            (safe_area["height"] / 2) / max(-bounds["y"], bounds["y"] + bounds["height"]),
        )
    else:
        if geometry["ratio"] > 1.25:
            number["x"] = width * 0.235
            left = max(number["x"] + note_width / 2 + gap, width * 0.37)
            scene_area = make_box(left, margin, width - left - margin, height - 2 * margin)
        else:
            usable_height = min(safe_area["height"], 239 * scale)
            top = (height - usable_height) / 2
            number["y"] = top + (usable_height - note_height / 2 if number_below else note_height / 2)
            scene_top = top if number_below else top + note_height + gap
            scene_area = make_box(margin, scene_top, safe_area["width"], usable_height - note_height - gap)

        scene_scale = min(1.38 * scale, scene_area["width"] / bounds["width"], scene_area["height"] / bounds["height"])
        scene_x = scene_area["x"] + scene_area["width"] / 2 - (bounds["x"] + bounds["width"] / 2) * scene_scale
        scene_y = scene_area["y"] + scene_area["height"] / 2 - (bounds["y"] + bounds["height"] / 2) * scene_scale

    scene = {"x": scene_x, "y": scene_y, "scale": scene_scale}
    number_zone = make_box(number["x"] - note_width / 2, number["y"] - note_height / 2, note_width, note_height)
    occupied = [transform_box(bounds, **scene), number_zone]
    capacity = int(max(width, height) / geometry["unit"] * 5)
    motes = place_stars(width, height, occupied, f"{theme}-{width}-{height}", count=min(25, 4 + capacity))
    frames = [
        {**inset_rectangle(width, height, offset * scale), "stroke_width": stroke * scale}
        for offset, stroke in ((6, 1.05), (9, 0.52))
    ] if framed else []

    return {
        **composition, "scene": scene, "motes": motes, "bounds": bounds,
        "number_zone": number_zone, "concentric": concentric, "frames": frames,
    }
