from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache
from apps.stores.models import Inventory


@receiver(post_save, sender=Inventory)
@receiver(post_delete, sender=Inventory)
def invalidate_store_inventory_cache(sender, instance, **kwargs):
    """
    Invalidates the Redis cache for a store's inventory when changes occur.
    """
    cache_key = f"store_inventory:{instance.store_id}"
    cache.delete(cache_key)
