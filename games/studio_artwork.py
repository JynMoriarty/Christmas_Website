"""Placement des créations de l'atelier aux proportions du pavage existant."""

from dataclasses import dataclass

from django.template.loader import render_to_string


@dataclass(frozen=True)
class Artwork:
    title: str
    number: tuple[int, int]
    wide_side: str
    tall_side: str


ARTWORK = {
    "holly_paper": Artwork("Houx Art nouveau", (146, 47), "left", "top"),
    "snowy_chalet": Artwork("Chalet des neiges", (50, 42), "right", "top"),
    "nutcracker": Artwork("Théâtre impérial", (151, 58), "left", "top"),
    "christmas_wreath": Artwork("Couronne d’orfèvrerie", (100, 97), "center", "center"),
    "striped_paper": Artwork("Confiserie rétro", (144, 146), "left", "bottom"),
    "winter_village": Artwork("Village de collection", (152, 43), "left", "top"),
    "christmas_embroidery": Artwork("Broderie scandinave", (100, 100), "center", "center"),
    "christmas_bells": Artwork("Cloches de la Renaissance", (150, 144), "left", "bottom"),
    "christmas_ornaments": Artwork("Ornements en verre soufflé", (149, 46), "left", "top"),
    "christmas_clock": Artwork("Horloge Art déco", (100, 158), "center", "bottom"),
    "star_paper": Artwork("Cartographie céleste", (150, 149), "left", "bottom"),
    "rocking_horse": Artwork("Cheval en bois peint", (146, 148), "left", "bottom"),
    "enchanted_forest": Artwork("Forêt de papier découpé", (102, 43), "right", "top"),
    "winter_botanical": Artwork("Herbier d’hiver", (149, 147), "left", "bottom"),
    "pine_cones": Artwork("Pommes de pin en marqueterie", (53, 146), "right", "bottom"),
    "mistletoe": Artwork("Gui sur porcelaine", (52, 146), "right", "center"),
    "poinsettias": Artwork("Poinsettias flamands", (149, 146), "left", "bottom"),
    "tartan_paper": Artwork("Tartan écossais", (100, 100), "center", "center"),
    "candlelight": Artwork("Veillée victorienne", (49, 42), "right", "top"),
    "gingerbread_house": Artwork("Maison en pain d’épices", (149, 46), "left", "top"),
    "starry_night": Artwork("Nuit impressionniste", (150, 148), "left", "bottom"),
    "christmas_sleigh": Artwork("Traîneau de conte", (49, 48), "right", "top"),
    "snowflakes": Artwork("Cristaux à l’aquarelle", (149, 149), "left", "bottom"),
    "winter_reindeer": Artwork("Renne en vitrail", (100, 154), "center", "center"),
}

REFERENCE_SIZE = 200


def artwork_placement(width, height, artwork):
    unit = min(width, height)
    scale = unit / REFERENCE_SIZE
    spare_x, spare_y = width - unit, height - unit
    x, y = spare_x / 2, spare_y / 2
    number_x, number_y = artwork.number
    accents = []

    if spare_x >= unit * .58:
        if artwork.wide_side == "center":
            accents = [(x / 2, height * .38), (width - x / 2, height * .62)]
        else:
            left = artwork.wide_side == "left"
            x = spare_x * (.12 if left else .88)
            dock = (x + unit + width) / 2 if left else x / 2
            number_x = (dock - x) / scale
            accents = [(dock, height * (.26 if number_y >= 100 else .73))]
            if spare_x >= unit * 1.6:
                edge = x + unit if left else x
                accents.append(((edge + dock) / 2, height * .52))
    elif spare_y >= unit * .58:
        if artwork.tall_side == "center":
            accents = [(width * .45, y / 2), (width * .55, height - y / 2)]
        else:
            above = artwork.tall_side == "top"
            y = spare_y * (.82 if above else .18)
            dock = y / 2 if above else (y + unit + height) / 2
            number_y = (dock - y) / scale
            if spare_y >= unit * 1.1:
                accents = [(width * (.76 if number_x < 100 else .24), dock)]
            if spare_y >= unit * 1.6:
                edge = y if above else y + unit
                accents.append((width * .55, (edge + dock) / 2))

    return {
        "art_x": round(x, 4),
        "art_y": round(y, 4),
        "art_scale": round(scale, 5),
        "number_x": round(x + number_x * scale, 4),
        "number_y": round(y + number_y * scale, 4),
        "number_scale": round(unit / 143, 5),
        "accents": [(round(ax, 4), round(ay, 4)) for ax, ay in accents],
        "accent_scale": round(unit / 108, 5),
    }


def render_artwork(cell, namespace):
    theme = cell["theme"]
    artwork = ARTWORK[theme]
    width, height = cell["width"], cell["height"]
    day = cell["day_number"]
    return render_to_string(f"games/studio_artwork/{theme}.svg", {
        "width": width,
        "height": height,
        "day": day,
        "theme": theme,
        "title": artwork.title,
        "p": f"studio-art-{namespace}-{day}-{theme.replace('_', '-')}",
        **artwork_placement(width, height, artwork),
    })
