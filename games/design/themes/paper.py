def centered_artwork(geometry, theme):
    scale = geometry["unit"] / 180
    return {
        "template": f"games/components/artwork/{theme}.html",
        "frame": "none",
        "mode": "full_face",
        "artwork": {"x": 0, "y": 0, "width": geometry["width"], "height": geometry["height"]},
        "number": {"x": geometry["center_x"], "y": geometry["center_y"], "size": 36 * scale},
        "scale": scale,
    }
