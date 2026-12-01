DESIGN_VERSION = 3

PALETTES = {
    "ivory": {
        "background": "#F5E9D2",
        "highlight": "#FFF8E9",
        "shadow": "#D8C5A3",
        "accent": "#987344",
        "accent_light": "#B99859",
        "text": "#543A2B",
    },

    "antique_gold": {
        "background": "#C9A45C",
        "highlight": "#E5C889",
        "shadow": "#A17A39",
        "accent": "#79532F",
        "accent_light": "#F5E9D2",
        "text": "#543A2B",
    },

    "forest": {
        "background": "#153C2C",
        "highlight": "#315B45",
        "shadow": "#081E15",
        "accent": "#B99859",
        "accent_light": "#E8D19C",
        "text": "#F8EDD7",
    },

    "burgundy": {
        "background": "#68252F",
        "highlight": "#91434D",
        "shadow": "#351019",
        "accent": "#B99859",
        "accent_light": "#E8D19C",
        "text": "#F8EDD7",
    },

    "midnight": {
        "background": "#182C43",
        "highlight": "#344E69",
        "shadow": "#091523",
        "accent": "#C4AD7E",
        "accent_light": "#F0DFB9",
        "text": "#F8EDD7",
    },
}


PALETTE_DISTRIBUTION = {
    "ivory": 7,
    "antique_gold": 5,
    "forest": 4,
    "burgundy": 4,
    "midnight": 4,
}


THEMES_BY_PALETTE = {
    "ivory": (
        "holly_paper",
        "snowy_chalet",
        "nutcracker",
        "christmas_wreath",
        "striped_paper",
        "winter_village",
        "christmas_embroidery",
    ),

    "antique_gold": (
        "christmas_bells",
        "christmas_ornaments",
        "christmas_clock",
        "star_paper",
        "rocking_horse",
    ),

    "forest": (
        "enchanted_forest",
        "winter_botanical",
        "pine_cones",
        "mistletoe",
    ),

    "burgundy": (
        "poinsettias",
        "tartan_paper",
        "candlelight",
        "gingerbread_house",
    ),

    "midnight": (
        "starry_night",
        "christmas_sleigh",
        "snowflakes",
        "winter_reindeer",
    ),
}


THEMES = tuple(
    theme
    for themes in THEMES_BY_PALETTE.values()
    for theme in themes
)