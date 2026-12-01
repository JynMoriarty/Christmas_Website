from .themes.forest import build_forest_composition
from .themes.bells import build_bells_composition
from .themes.holly import build_holly_composition
from .themes.poinsettias import build_poinsettias_composition
from .themes.starry_night import build_starry_night_composition

ARTWORK_ROOT = "games/components/artwork/"


COMPOSITIONS = {
    "enchanted_forest": {
        "template": "forest.html",
        "frame": "floral",
        "mode": "illustration",
    },

    "christmas_bells": {
        "template": "bells.html",
        "frame": "classic",
        "mode": "illustration",
    },

}


def build_composition(theme, geometry):

    if theme == "enchanted_forest":
        return build_forest_composition(geometry)
    if theme == "christmas_bells":
        return build_bells_composition(geometry)
    if theme == "holly_paper":
        return build_holly_composition(geometry)
    if theme == "poinsettias":
        return build_poinsettias_composition(geometry)
    if theme == "starry_night":
        return build_starry_night_composition(geometry)
    # Conserver tout le reste de la fonction.
    width = geometry["width"]
    height = geometry["height"]
    unit = geometry["unit"]

    config = COMPOSITIONS.get(theme)

    number = {
        "x": width / 2,
        "y": height / 2,
        "size": unit * 0.28,
    }

    # Les thèmes pas encore dessinés conservent
    # temporairement leur apparence générique.

    if config is None:

        return {
            "template": None,
            "frame": "classic",
            "mode": "placeholder",
            "number": number,
            "medallion": False,
        }

    mode = config["mode"]

    if mode == "pattern":

        artwork = {
            "x": 0,
            "y": 0,
            "width": width,
            "height": height,
        }

        medallion = True

    else:

        margin = unit * 0.13

        if geometry["ratio"] > 1.25:

            # Composition horizontale :
            # numéro à gauche, illustration à droite.

            number["x"] = width * 0.23

            artwork = {
                "x": width * 0.40,
                "y": margin,
                "width": width * 0.60 - margin,
                "height": height - margin * 2,
            }

        else:

            # Composition verticale ou carrée :
            # numéro en haut, illustration en dessous.

            number["y"] = height * 0.20

            artwork = {
                "x": margin,
                "y": height * 0.32,
                "width": width - margin * 2,
                "height": height * 0.68 - margin,
            }

        medallion = False

    return {
        "template": ARTWORK_ROOT + config["template"],
        "frame": config["frame"],
        "mode": mode,
        "artwork": artwork,
        "number": number,
        "medallion": medallion,
        "pattern_scale": unit / 180,
    }
