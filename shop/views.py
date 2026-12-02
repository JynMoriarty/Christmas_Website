import uuid
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import OperationalError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe
from games.models import PlayerSeason
from scoring.queries import with_scores
from .models import ShopItem, Purchase
from .services import buy, use_inventory, active_protection
from django.utils import timezone
from .models import InventoryUse, ScoreEffect


@never_cache
@login_required
@require_safe
def catalog(request, year):
    member = get_object_or_404(with_scores(PlayerSeason.objects.select_related('calendar')), calendar__year=year, calendar__is_published=True, user=request.user, is_active=True)
    purchases = Purchase.objects.filter(participation=member).select_related('item').order_by('-purchased_at')
    inventory = {}
    for purchase in purchases.filter(puzzle_use__isnull=True, inventory_use__isnull=True).order_by("purchased_at", "pk"):
        group = inventory.setdefault(purchase.item_id, {"purchase": purchase, "quantity": 0})
        group["quantity"] += 1
    puzzle_history = purchases.filter(puzzle_use__isnull=False).select_related("puzzle_use__day").order_by("-puzzle_use__used_at")
    entries = []
    for item in ShopItem.objects.filter(calendar=member.calendar, enabled=True).order_by('pk'):
        count = purchases.filter(item=item).count()
        entries.append({'item':item, 'count':count, 'token':uuid.uuid4(), 'can_buy':member.calendar.shop_is_open and item.remaining > 0 and count < item.player_limit and member.balance >= item.price})
    return render(request, 'shop/catalog.html', {'calendar':member.calendar,'member':member,'entries':entries,'inventory':list(inventory.values()), 'inventory_count':sum(group['quantity'] for group in inventory.values()), 'puzzle_history':puzzle_history, 'targets':PlayerSeason.objects.filter(calendar=member.calendar,is_active=True).exclude(pk=member.pk).select_related('user'), 'history':InventoryUse.objects.filter(participation=member).order_by('-used_at'), 'received':InventoryUse.objects.filter(target=member,kind='coal').order_by('-used_at'), 'effects':ScoreEffect.objects.filter(participation=member).order_by('-created_at'), 'protection':active_protection(member,timezone.now()) if member.calendar.shop_is_open else None})


@never_cache
@login_required
@require_POST
def purchase(request, year, item_id):
    get_object_or_404(PlayerSeason, calendar__year=year, calendar__is_published=True, user=request.user, is_active=True)
    try:
        buy(user=request.user, year=year, item_id=item_id, token=uuid.UUID(request.POST.get('token','')))
        messages.success(request, 'Achat enregistré dans ton inventaire.')
    except (ValueError, ValidationError) as exc:
        messages.error(request, 'Demande invalide.' if isinstance(exc, ValueError) else exc.messages[0])
    except OperationalError:
        messages.error(request, 'Boutique occupée. Vérifie ton inventaire avant de réessayer.')
    return redirect('shop:catalog', year=year)


@never_cache
@login_required
@require_POST
def activate(request, year, purchase_id):
    try:
        target = request.POST.get('target')
        use_inventory(user=request.user, year=year, purchase_id=purchase_id, target_id=int(target) if target else None, message=request.POST.get('message','').strip())
        messages.success(request, 'Objet utilisé.')
    except (ValidationError, ValueError) as exc:
        messages.error(request, exc.messages[0] if isinstance(exc, ValidationError) else 'Demande invalide.')
    except OperationalError:
        messages.error(request, 'Boutique occupée. Vérifie ton inventaire.')
    return redirect('shop:catalog', year=year)


@never_cache
@login_required
@require_POST
def acknowledge_coal(request, use_id):
    InventoryUse.objects.filter(pk=use_id, kind='coal', target__user=request.user,
        target__is_active=True, target__calendar__is_published=True,
        acknowledged_at__isnull=True).update(acknowledged_at=timezone.now())
    return redirect('home')
