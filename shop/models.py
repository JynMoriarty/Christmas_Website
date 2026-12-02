from django.db import models
from django.db.models import F, Q
from django.core.validators import MinValueValidator


class ShopItem(models.Model):
    class Kind(models.TextChoices):
        DOUBLE = 'double', 'Double points'
        JOKER = 'joker', 'Joker'
        COPY = 'copy', 'Copieur'
        COAL = 'coal', 'Charbon'
        SHIELD = 'shield', 'Bouclier'
        MIRROR = 'mirror', 'Miroir'
        CLEANSE = 'cleanse', 'Purificateur'

    calendar = models.ForeignKey('games.AdventCalendar', on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    price = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    released_stock = models.PositiveIntegerField(default=0, verbose_name='Stock mis en vente (cumulé)')
    total_stock = models.PositiveIntegerField(verbose_name='Plafond de stock édition')
    sold = models.PositiveIntegerField(default=0, editable=False)
    player_limit = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    enabled = models.BooleanField(default=False)
    protection_hours = models.PositiveIntegerField(default=24, validators=[MinValueValidator(1)])

    class Meta:
        constraints = [models.UniqueConstraint(fields=['calendar','kind'], name='shop_unique_kind'),
            models.CheckConstraint(condition=Q(sold__lte=F('released_stock'), released_stock__lte=F('total_stock'), price__gt=0, player_limit__gt=0, protection_hours__gt=0), name='shop_valid_stock')]
        verbose_name = 'Article de boutique'
        verbose_name_plural = 'Articles de boutique'

    @property
    def remaining(self):
        return self.released_stock - self.sold

    def __str__(self):
        return f'{self.calendar} — {self.get_kind_display()}'


class Purchase(models.Model):
    item = models.ForeignKey(ShopItem, on_delete=models.PROTECT)
    participation = models.ForeignKey('games.PlayerSeason', on_delete=models.PROTECT)
    price = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    purchased_at = models.DateTimeField(auto_now_add=True)
    token = models.UUIDField(unique=True, editable=False)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(price__gt=0), name='shop_purchase_positive')]
        verbose_name = 'Achat'
        verbose_name_plural = 'Achats et inventaires'


class PuzzleUse(models.Model):
    purchase = models.OneToOneField(Purchase, on_delete=models.PROTECT, related_name='puzzle_use')
    day = models.ForeignKey('games.AdventDay', on_delete=models.PROTECT)
    participation = models.ForeignKey('games.PlayerSeason', on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=ShopItem.Kind.choices)
    copied_submission = models.ForeignKey('scoring.Submission', null=True, blank=True, on_delete=models.PROTECT)
    used_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['participation', 'day', 'kind'], name='shop_one_puzzle_bonus_kind')]


class InventoryUse(models.Model):
    purchase = models.OneToOneField(Purchase, on_delete=models.PROTECT, related_name='inventory_use')
    participation = models.ForeignKey('games.PlayerSeason', on_delete=models.PROTECT, related_name='inventory_uses')
    target = models.ForeignKey('games.PlayerSeason', null=True, blank=True, on_delete=models.PROTECT, related_name='targeted_uses')
    kind = models.CharField(max_length=16, choices=ShopItem.Kind.choices)
    message = models.CharField(max_length=200, blank=True)
    used_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    consumed_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=32, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)


class ScoreEffect(models.Model):
    use = models.OneToOneField(InventoryUse, on_delete=models.PROTECT)
    participation = models.ForeignKey('games.PlayerSeason', on_delete=models.PROTECT)
    points = models.IntegerField()
    restored_loss = models.OneToOneField('self', null=True, blank=True, on_delete=models.PROTECT, related_name='restoration')
    created_at = models.DateTimeField(auto_now_add=True)
