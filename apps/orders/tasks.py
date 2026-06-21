import logging
from celery import shared_task
from apps.orders.models import Order

logger = logging.getLogger(__name__)


@shared_task
def send_order_confirmation(order_id):
    """
    Asynchronous Celery task simulating order dispatch notifications.
    """
    try:
        order = Order.objects.select_related('store').get(id=order_id)
        logger.info(
            "----- [Celery Task] ORDER CONFIRMATION SENT -----\n"
            "Order ID: %s\n"
            "Store: %s\n"
            "Status: %s\n"
            "Created At: %s\n"
            "-------------------------------------------------",
            order.id, order.store.name, order.status, order.created_at
        )
        return f"Order {order_id} confirmation simulated successfully."
    except Order.DoesNotExist:
        logger.error("Order %s does not exist. Cannot send confirmation.", order_id)
        return f"Order {order_id} not found."
