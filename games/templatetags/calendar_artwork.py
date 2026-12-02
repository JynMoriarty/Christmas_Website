from itertools import count

from django import template

from games.design.themes.candlelight import build_candlelight_composition
from games.design.themes.christmas_clock import build_christmas_clock_composition
from games.design.themes.christmas_embroidery import build_christmas_embroidery_composition
from games.design.themes.christmas_ornaments import build_christmas_ornaments_composition
from games.design.themes.christmas_sleigh import build_christmas_sleigh_composition
from games.design.themes.christmas_wreath import build_christmas_wreath_composition
from games.design.themes.gingerbread_house import build_gingerbread_house_composition
from games.design.themes.mistletoe import build_mistletoe_composition
from games.design.themes.nutcracker import build_nutcracker_composition
from games.design.themes.pine_cones import build_pine_cones_composition
from games.design.themes.rocking_horse import build_rocking_horse_composition
from games.design.themes.snowflakes import build_snowflakes_composition
from games.design.themes.snowy_chalet import build_snowy_chalet_composition
from games.design.themes.star_paper import build_star_paper_composition
from games.design.themes.striped_paper import build_striped_paper_composition
from games.design.themes.tartan_paper import build_tartan_paper_composition
from games.design.themes.winter_botanical import build_winter_botanical_composition
from games.design.themes.winter_reindeer import build_winter_reindeer_composition
from games.design.themes.winter_village import build_winter_village_composition

register = template.Library()

SCENE_COMPOSITIONS = {
    "snowy_chalet": build_snowy_chalet_composition,
    "winter_village": build_winter_village_composition,
    "rocking_horse": build_rocking_horse_composition,
    "gingerbread_house": build_gingerbread_house_composition,
    "christmas_sleigh": build_christmas_sleigh_composition,
    "winter_reindeer": build_winter_reindeer_composition,
}

RENDER_COMPOSITIONS = {
    "striped_paper": build_striped_paper_composition,
    "star_paper": build_star_paper_composition,
    "tartan_paper": build_tartan_paper_composition,
    "christmas_embroidery": build_christmas_embroidery_composition,
    "snowflakes": build_snowflakes_composition,
    "winter_botanical": build_winter_botanical_composition,
    "christmas_wreath": build_christmas_wreath_composition,
    "christmas_ornaments": build_christmas_ornaments_composition,
    "christmas_clock": build_christmas_clock_composition,
    "nutcracker": build_nutcracker_composition,
    "pine_cones": build_pine_cones_composition,
    "mistletoe": build_mistletoe_composition,
    "candlelight": build_candlelight_composition,
    **SCENE_COMPOSITIONS,
}


@register.simple_tag(takes_context=True)
def render_cell_artwork(context, cell):
    """Habille les façades génériques sans modifier les instantanés d’édition."""
    theme = cell.get("theme")
    builder = RENDER_COMPOSITIONS.get(theme)
    if builder is None or cell["composition"]["mode"] != "placeholder":
        return cell

    # Les inclusions ont des portées distinctes. Le premier état de rendu
    # appartient au document et partage son compteur entre toutes les cases.
    document_state = context.render_context.dicts[1]
    # Les nouveaux identifiants laissent intacts ceux des façades déjà validées.
    prefix = "cell-scene" if theme in SCENE_COMPOSITIONS else "cell-artwork"
    sequence_key = (render_cell_artwork, prefix)
    sequence = document_state.get(sequence_key)
    if sequence is None:
        sequence = document_state[sequence_key] = count(1)
    composition = builder(cell["geometry"])
    return {
        **cell,
        "composition": composition,
        "number": composition["number"],
        "artwork_id": f"{prefix}-{next(sequence)}",
    }
