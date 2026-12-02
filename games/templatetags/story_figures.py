from django import template

from games.figure_visibility import figures_are_visible
from games.story_figures import FIGURES


register = template.Library()


@register.inclusion_tag("components/elves/figure.html")
def story_figure(key, scale=None):
    figure = FIGURES[key]
    return {
        "figure": figure,
        "shape_template": f"components/elves/{figure.artwork}",
        "p": f"scene-figure-{key}",
        "letter": figure.letter,
        "scale": scale,
    }


@register.inclusion_tag("components/elves/figure.html")
def visible_story_figure(key, calendar=None):
    if not figures_are_visible(calendar):
        return {}
    return {**story_figure(key), "surroundings": f"components/elves/surroundings/{key}.svg"}
