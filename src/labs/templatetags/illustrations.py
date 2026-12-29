from django import template
from django.templatetags.static import static

from labs.artwork import AVATARS, COVER_LABELS, default_avatar, default_cover

register = template.Library()


@register.filter
def avatar_url(advisor):
    number = advisor.avatar_id if advisor.avatar_id in AVATARS else default_avatar(advisor)
    return static(f"images/avatars/{number}.svg")


@register.filter
def lab_cover_url(lab):
    key = lab.cover_key if lab.cover_key in COVER_LABELS else default_cover(lab)
    return static(f"images/schools/{key}.webp")
