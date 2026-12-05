import logging

import requests
from django.conf import settings
from rest_framework.exceptions import APIException

logger = logging.getLogger(__name__)


class PaymentGatewayError(APIException):
    status_code = 502
    default_detail = "خطا در برقراری ارتباط با درگاه پرداخت زیبال."


class ZibalClient:
    REQUEST_URL = "https://gateway.zibal.ir/v1/request"
    VERIFY_URL = "https://gateway.zibal.ir/v1/verify"
    START_PAY_URL = "https://gateway.zibal.ir/start/{track_id}"

    def request_payment(
        self,
        *,
        amount_toman: int,
        order_id: str,
        mobile: str,
        description: str,
    ) -> dict:
        payload = {
            "merchant": settings.ZIBAL_MERCHANT,
            "amount": amount_toman * 10,  # Zibal requires Rials
            "callbackUrl": settings.ZIBAL_CALLBACK_URL,
            "orderId": order_id,
            "mobile": mobile,
            "description": description,
        }
        try:
            resp = requests.post(self.REQUEST_URL, json=payload, timeout=10)
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as exc:
            logger.error("Zibal request failed for order %s: %s", order_id, exc)
            raise PaymentGatewayError() from exc

        if data.get("result") != 100:
            logger.warning("Zibal rejected payment request: %s", data)
            raise PaymentGatewayError(detail=data.get("message", "درخواست پرداخت ناموفق بود."))

        track_id = str(data["trackId"])
        return {
            "track_id": track_id,
            "payment_url": self.START_PAY_URL.format(track_id=track_id),
        }

    def verify_payment(self, *, track_id: str) -> dict:
        payload = {
            "merchant": settings.ZIBAL_MERCHANT,
            "trackId": int(track_id),
        }
        try:
            resp = requests.post(self.VERIFY_URL, json=payload, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            logger.error("Zibal verify failed for track_id %s: %s", track_id, exc)
            raise PaymentGatewayError() from exc


zibal_client = ZibalClient()