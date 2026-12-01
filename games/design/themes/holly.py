def build_holly_composition(geometry):
    scale = geometry["unit"] / 180

    return {
        "template": "games/components/artwork/holly_paper.html",
        "mode": "full_face",
        "frame": "none",
        "artwork": {
            "x": 0,
            "y": 0,
            "width": geometry["width"],
            "height": geometry["height"],
        },
        "number": {
            "x": geometry["center_x"],
            "y": geometry["center_y"],
            "size": 27 * scale,
        },
        "pattern_scale": scale,
        "medallion": {
            "outer": {"rx": 32 * scale, "ry": 27 * scale, "stroke_width": 2 * scale},
            "inner": {"rx": 27 * scale, "ry": 22 * scale, "stroke_width": 0.7 * scale},
        },
    }
