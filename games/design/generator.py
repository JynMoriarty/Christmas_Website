import random

from .constants import (
    DESIGN_VERSION,
    PALETTES,
    PALETTE_DISTRIBUTION,
    THEMES_BY_PALETTE,
)

from .compositions import build_composition

from .geometry import (
    build_geometry,
    inset_rectangle,
)


def build_frame(geometry):

    width = geometry["width"]
    height = geometry["height"]
    unit = geometry["unit"]

    corner_size = unit * 0.14
    corner_inset = unit * 0.085

    return {
        "outer": inset_rectangle(
            width, height, unit * 0.035
        ),

        "inner": inset_rectangle(
            width, height, unit * 0.065
        ),

        "panel": inset_rectangle(
            width, height, unit * 0.10
        ),

        "corner_size": corner_size,

        "corners": [
            {
                "x": corner_inset,
                "y": corner_inset,
                "sx": 1,
                "sy": 1,
            },
            {
                "x": width - corner_inset,
                "y": corner_inset,
                "sx": -1,
                "sy": 1,
            },
            {
                "x": corner_inset,
                "y": height - corner_inset,
                "sx": 1,
                "sy": -1,
            },
            {
                "x": width - corner_inset,
                "y": height - corner_inset,
                "sx": -1,
                "sy": -1,
            },
        ],
    }

def generate_calendar_design(layout):

    rng = random.Random(
        f"{layout['seed']}:design:{DESIGN_VERSION}"
    )

    source_cells = layout["doors"]

    assignments = []

    for palette_name, themes in THEMES_BY_PALETTE.items():

        expected_count = PALETTE_DISTRIBUTION[palette_name]

        if len(themes) != expected_count:
            raise ValueError(
                f"Répartition invalide : {palette_name}"
            )

        for theme in themes:

            assignments.append({
                "theme": theme,
                "palette_name": palette_name,
            })

    if len(assignments) != len(source_cells):

        raise ValueError(
            "Le nombre de compositions ne correspond "
            "pas au nombre de cases."
        )

    rng.shuffle(assignments)

    cells = []

    for source, assignment in zip(
        source_cells,
        assignments,
    ):

        geometry = build_geometry(
            source,
            layout["width"],
            layout["height"],
        )

        theme = assignment["theme"]
        palette_name = assignment["palette_name"]

        composition = build_composition(
            theme,
            geometry,
        )

        cells.append({
            "day_number": source["day_number"],

            "x": source["x"],
            "y": source["y"],
            "width": source["width"],
            "height": source["height"],
            "points": source["points"],

            "theme": theme,

            "palette_name": palette_name,
            "palette": PALETTES[palette_name].copy(),

            "geometry": geometry,
            "frame": build_frame(geometry),

            "composition": composition,
            "number": composition["number"],
        })

    return {
        "layout_version": layout["version"],
        "design_version": DESIGN_VERSION,

        "seed": layout["seed"],

        "width": layout["width"],
        "height": layout["height"],

        "cells": cells,
    }