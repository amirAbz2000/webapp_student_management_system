import logging

from celery import shared_task

from apps.core.sms import get_sms_provider

logger = logging.getLogger(__name__)


@shared_task(
    name="notifications.send_sms_notification",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def send_sms_notification_task(phone: str, message: str) -> bool:
    provider = get_sms_provider()
    sent = provider.send_message(phone=phone, message=message)
    if not sent:
        logger.warning("SMS delivery returned False for %s***%s", phone[:4], phone[-2:])
    return sent