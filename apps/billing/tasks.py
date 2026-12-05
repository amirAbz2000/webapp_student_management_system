import logging

from celery import shared_task

from apps.billing.services import expire_overdue_subscriptions

logger = logging.getLogger(__name__)


@shared_task(name="billing.expire_overdue_subscriptions")
def expire_overdue_subscriptions_task() -> int:
    count = expire_overdue_subscriptions()
    logger.info("Expired %d overdue subscriptions.", count)
    return count