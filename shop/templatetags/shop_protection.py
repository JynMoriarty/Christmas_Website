from django import template
from django.utils import timezone
from games.models import PlayerSeason
from shop.services import active_protection

register = template.Library()

@register.simple_tag(takes_context=True)
def private_protection(context):
    user = context['request'].user
    if not user.is_authenticated:
        return None
    for member in PlayerSeason.objects.filter(user=user, is_active=True, calendar__is_published=True, calendar__is_finalized=False).select_related('calendar').order_by('-calendar__year'):
        if member.calendar.shop_is_open:
            protection = active_protection(member, timezone.now())
            if protection:
                return protection
    return None


@register.simple_tag(takes_context=True)
def pending_coal(context):
    from shop.models import InventoryUse
    user = context['request'].user
    if not user.is_authenticated:
        return None
    return InventoryUse.objects.filter(kind='coal', target__user=user,
        target__is_active=True, target__calendar__is_published=True,
        acknowledged_at__isnull=True).order_by('used_at', 'pk').first()
