from django import template

from games.studio_artwork import ARTWORK, render_artwork


register = template.Library()


@register.simple_tag
def artwork_title(theme):
    return ARTWORK[theme].title


@register.simple_tag
def artistic_face(cell, namespace):
    return render_artwork(cell, namespace)
