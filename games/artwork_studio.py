"""Read-only, staff-only workshop, independent of the published board."""
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .design.constants import PALETTES, THEMES_BY_PALETTE
from .design.geometry import build_geometry
from .design.generator import build_frame, generate_calendar_design
from .design.compositions import build_composition
from .layout import generate_calendar_layout
from .figure_visibility import may_view_visibility
from .story_figures import FIGURES

FORMATS = {
    "standard": (180, 205), "compact": (130, 130),
    "vertical": (150, 350), "square": (240, 240),
    "horizontal": (420, 170), "panoramic": (480, 130),
    "tall": (130, 480),
}

HOUSE_SEEDS = (2026, 42, 12345, 2412)
MAX_SEED = 2**32 - 1
HOUSE_ARTWORK = {"stable": "Façades stables", "artistic": "Nouvelles illustrations"}


def studio_cells(width, height):
    cells = []
    for palette, themes in THEMES_BY_PALETTE.items():
        for theme in themes:
            geometry = build_geometry(dict(x=0, y=0, width=width, height=height), width, height)
            composition = build_composition(theme, geometry)
            cells.append(dict(day_number=len(cells)+1, width=width, height=height,
                              theme=theme, palette_name=palette, palette=PALETTES[palette].copy(),
                              geometry=geometry, frame=build_frame(geometry),
                              composition=composition, number=composition["number"]))
    return cells


@never_cache
@staff_member_required
@require_safe
def artwork_studio(request):
    selected = request.GET.get("format", "standard")
    if selected not in FORMATS:
        selected = "standard"
    width, height = FORMATS[selected]
    return render(request, "games/artwork_studio.html", {
        "cells": studio_cells(width, height), "formats": FORMATS,
        "selected": selected, "width": width, "height": height,
        "can_preview_figures": may_view_visibility(request),
    })


@never_cache
@staff_member_required
@require_safe
def house_preview(request):
    seed = HOUSE_SEEDS[0]
    try:
        candidate = int(request.GET.get("seed", seed))
    except ValueError:
        candidate = seed
    if 0 <= candidate <= MAX_SEED:
        seed = candidate

    artwork = request.GET.get("artwork", "stable")
    if artwork not in HOUSE_ARTWORK:
        artwork = "stable"

    design = generate_calendar_design(generate_calendar_layout(seed=seed))
    return render(request, "games/artwork_studio_house.html", {
        "cells": design["cells"],
        "seed": seed,
        "preset_seeds": HOUSE_SEEDS,
        "max_seed": MAX_SEED,
        "artwork": artwork,
        "artwork_options": HOUSE_ARTWORK,
        "show_story_figures": may_view_visibility(request),
    })


@never_cache
@staff_member_required
@require_safe
def figure_gallery(request):
    if not may_view_visibility(request):
        raise PermissionDenied
    figures = sorted(FIGURES.items(), key=lambda entry: entry[1].location)
    return render(request, "games/studio_figures.html", {"figures": figures})
