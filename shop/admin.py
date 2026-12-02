from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from unfold.admin import ModelAdmin
from .models import ShopItem, Purchase


@admin.register(ShopItem)
class ShopItemAdmin(ModelAdmin):
    list_display = ('calendar','kind','price','remaining','sold','total_stock','player_limit','enabled')
    list_filter = ('calendar','enabled')
    def get_readonly_fields(self, request, obj=None):
        return ('sold','calendar','kind') if obj else ('sold',)
    def has_delete_permission(self, request, obj=None):
        return False
    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request,obj) and not (obj and obj.calendar.is_finalized)
    @transaction.atomic
    def save_model(self, request, obj, form, change):
        from games.models import AdventCalendar
        if not AdventCalendar.objects.filter(pk=obj.calendar_id,is_finalized=False).update(year=F('year')):
            raise PermissionDenied
        if change:
            obj.sold = ShopItem.objects.get(pk=obj.pk).sold
        obj.full_clean()
        super().save_model(request,obj,form,change)


@admin.register(Purchase)
class PurchaseAdmin(ModelAdmin):
    list_display = ('participation','item','price','purchased_at')
    list_filter = ('item__calendar','item__kind')
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

from .models import PuzzleUse

@admin.register(PuzzleUse)
class PuzzleUseAdmin(ModelAdmin):
    list_display = ('participation', 'day', 'kind', 'used_at')
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

from .models import InventoryUse, ScoreEffect

@admin.register(InventoryUse)
class InventoryUseAdmin(ModelAdmin):
    list_display = ('participation','kind','target','used_at','expires_at','outcome')
    list_filter = ('kind','participation__calendar')
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(ScoreEffect)
class ScoreEffectAdmin(InventoryUseAdmin):
    list_display = ('participation','points','created_at')
    list_filter = ('participation__calendar',)
