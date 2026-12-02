from math import cos, radians, sin

from ..decorations import make_box
from .traditional import traditional_artwork


def build_christmas_clock_composition(geometry):
    composition = traditional_artwork(geometry, "christmas_clock", make_box(-56, -71, 112, 145))
    hours = [
        {"label": numeral, "x": round(26 * sin(radians(index * 30)), 4),
         "y": round(-14 - 26 * cos(radians(index * 30)), 4)}
        for index, numeral in enumerate(("XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI"))
    ]
    return {**composition, "hours": hours}
