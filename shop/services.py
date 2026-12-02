from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from games.models import AdventCalendar, PlayerSeason
from scoring.queries import with_scores
from .models import Purchase, ShopItem


@transaction.atomic
def buy(*, user, year, item_id, token):
    # Acquire a database write lock before reading balances (including SQLite).
    calendar_qs = AdventCalendar.objects.filter(year=year, is_published=True, is_finalized=False)
    if not calendar_qs.update(year=F('year')):
        raise ValidationError('Boutique indisponible.')
    calendar = calendar_qs.get()
    member = PlayerSeason.objects.filter(calendar=calendar, user=user, is_active=True).first()
    if not member or not calendar.shop_is_open:
        raise ValidationError('Boutique fermée.')
    previous = Purchase.objects.filter(token=token).first()
    if previous:
        if previous.participation_id == member.pk and previous.item_id == item_id:
            return previous
        raise ValidationError('Demande invalide.')
    item = ShopItem.objects.filter(pk=item_id, calendar=calendar, enabled=True).first()
    if not item or item.remaining <= 0:
        raise ValidationError('Article indisponible.')
    if Purchase.objects.filter(item=item, participation=member).count() >= item.player_limit:
        raise ValidationError('Limite individuelle atteinte.')
    if with_scores(PlayerSeason.objects.filter(pk=member.pk)).get().balance < item.price:
        raise ValidationError('Solde insuffisant.')
    if not ShopItem.objects.filter(pk=item.pk, sold__lt=F('released_stock')).update(sold=F('sold')+1):
        raise ValidationError('Stock épuisé.')
    return Purchase.objects.create(item=item, participation=member, price=item.price, token=token)


def puzzle_options(user, day):
    from scoring.models import Submission
    from .models import PuzzleUse
    member = PlayerSeason.objects.filter(user=user, calendar=day.calendar, is_active=True).first()
    if not member or not day.is_available:
        return [], [], False, 1
    uses = set(PuzzleUse.objects.filter(participation=member, day=day).values_list('kind', flat=True))
    attempts = Submission.objects.filter(participation=member, day=day).count()
    options = []
    for kind in (ShopItem.Kind.DOUBLE, ShopItem.Kind.JOKER, ShopItem.Kind.COPY):
        count = Purchase.objects.filter(participation=member, item__kind=kind, puzzle_use__isnull=True).count()
        eligible = kind not in uses and ((kind == ShopItem.Kind.JOKER and attempts == 1) or (kind != ShopItem.Kind.JOKER and attempts == 0 and not uses.intersection({ShopItem.Kind.DOUBLE, ShopItem.Kind.COPY})))
        if count and eligible:
            options.append({'kind': kind, 'label': kind.label, 'count': count})
    targets = PlayerSeason.objects.filter(calendar=day.calendar, is_active=True, submissions__day=day).exclude(pk=member.pk).select_related('user').distinct()
    return options, targets, ShopItem.Kind.DOUBLE in uses, 2 if ShopItem.Kind.JOKER in uses else 1


@transaction.atomic
def use_puzzle_bonus(*, user, day, kind, target_id=None):
    from scoring.models import Submission
    from scoring.forms import PlayerAnswerForm
    from .models import PuzzleUse
    AdventCalendar.objects.filter(pk=day.calendar_id).update(year=F('year'))
    day = type(day).objects.select_related('calendar').get(pk=day.pk)
    options, targets, _, _ = puzzle_options(user, day)
    if kind not in [option['kind'] for option in options]:
        raise ValidationError('Bonus indisponible pour cette énigme.')
    member = PlayerSeason.objects.get(user=user, calendar=day.calendar, is_active=True)
    purchase = Purchase.objects.filter(participation=member, item__kind=kind, puzzle_use__isnull=True).order_by('pk').first()
    if not purchase:
        raise ValidationError('Objet indisponible.')
    source = None
    if kind == ShopItem.Kind.COPY:
        target = targets.filter(pk=target_id).first()
        if not target:
            raise ValidationError('Cible indisponible.')
        source = Submission.objects.filter(participation=target, day=day).order_by('-attempt_number').first()
        ids = [choice['id'] for choice in source.selected_choices]
        answer = source.answer_text if day.question_type == day.QuestionType.TEXT else (ids[0] if day.question_type == day.QuestionType.SINGLE and ids else ids)
        form = PlayerAnswerForm(day, {'answer': answer})
        if not form.is_valid():
            raise ValidationError('Cette réponse ne peut plus être copiée.')
        Submission.objects.create(participation=member, day=day, attempt_number=1, **form.answer_values())
    return PuzzleUse.objects.create(purchase=purchase, participation=member, day=day, kind=kind, copied_submission=source)


def active_protection(member, now):
    from .models import InventoryUse
    return InventoryUse.objects.filter(participation=member, kind__in=['shield', 'mirror'], consumed_at__isnull=True, expires_at__gt=now).first()


@transaction.atomic
def use_inventory(*, user, year, purchase_id, target_id=None, message=''):
    from datetime import timedelta
    from django.utils import timezone
    from .models import InventoryUse, ScoreEffect
    calendars = AdventCalendar.objects.filter(year=year, is_published=True, is_finalized=False)
    if not calendars.update(year=F('year')):
        raise ValidationError('Édition indisponible.')
    calendar = calendars.get()
    member = PlayerSeason.objects.filter(calendar=calendar, user=user, is_active=True).first()
    if not member or not calendar.shop_is_open:
        raise ValidationError('Boutique fermée.')
    purchase = Purchase.objects.select_related('item').filter(pk=purchase_id, participation=member, item__calendar=calendar, inventory_use__isnull=True, puzzle_use__isnull=True).first()
    if not purchase:
        raise ValidationError('Objet indisponible.')
    kind = purchase.item.kind
    now = timezone.now()
    if kind in ('shield', 'mirror'):
        if active_protection(member, now):
            raise ValidationError('Une protection est déjà active.')
        return InventoryUse.objects.create(purchase=purchase, participation=member, kind=kind, expires_at=now+timedelta(hours=purchase.item.protection_hours))
    if kind == 'cleanse':
        loss = ScoreEffect.objects.filter(participation=member, points__lt=0, restoration__isnull=True).order_by('-created_at', '-pk').first()
        if not loss:
            raise ValidationError('Aucun malus à purifier.')
        use = InventoryUse.objects.create(purchase=purchase, participation=member, kind=kind, consumed_at=now, outcome='restored')
        ScoreEffect.objects.create(use=use, participation=member, points=-loss.points, restored_loss=loss)
        return use
    if kind != 'coal':
        raise ValidationError('Cet objet s’utilise sur une énigme.')
    target = PlayerSeason.objects.filter(pk=target_id, calendar=calendar, is_active=True).exclude(pk=member.pk).first()
    if not target or len(message)>200:
        raise ValidationError('Cible ou message invalide.')
    def can_lose(player):
        losses = ScoreEffect.objects.filter(participation=player, points__lt=0)
        return losses.count()<3 and not losses.filter(created_at__gt=now-timedelta(hours=24)).exists()
    if not can_lose(target):
        raise ValidationError('Cette cible a atteint sa limite de malus.')
    use = InventoryUse.objects.create(purchase=purchase, participation=member, target=target, kind=kind, message=message, consumed_at=now)
    protection = active_protection(target, now)
    victim = target
    if protection:
        protection.consumed_at = now
        protection.outcome = 'blocked' if protection.kind == 'shield' else 'reflected'
        protection.save(update_fields=['consumed_at','outcome'])
        use.outcome = protection.outcome
        victim = None
        if protection.kind == 'mirror':
            sender_protection = active_protection(member, now)
            if sender_protection:
                sender_protection.consumed_at = now
                sender_protection.outcome = 'blocked'
                sender_protection.save(update_fields=['consumed_at','outcome'])
            elif can_lose(member):
                victim = member
    else:
        use.outcome = 'hit'
    if victim:
        ScoreEffect.objects.create(use=use, participation=victim, points=-5)
    use.save(update_fields=['outcome'])
    return use
