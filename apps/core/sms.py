import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class BaseSMSProvider:
    def send_otp(self, phone: str, code: str) -> bool:
        raise NotImplementedError

    def send_message(self, phone: str, message: str) -> bool:
        raise NotImplementedError


class ConsoleSMSProvider(BaseSMSProvider):
    def send_otp(self, phone: str, code: str) -> bool:
        # Never log raw OTPs in production; ConsoleSMSProvider is strictly for local dev/test
        logger.info("DEV SMS OTP sent to masked phone %s***%s", phone[:4], phone[-2:])
        return True

    def send_message(self, phone: str, message: str) -> bool:
        logger.info("DEV SMS Message sent to %s***%s", phone[:4], phone[-2:])
        return True


class KavenegarSMSProvider(BaseSMSProvider):
    BASE_URL = "https://api.kavenegar.com/v1/{api_key}/verify/lookup.json"

    def send_otp(self, phone: str, code: str) -> bool:
        url = self.BASE_URL.format(api_key=settings.KAVENEGAR_API_KEY)
        try:
            resp = requests.post(
                url,
                data={"receptor": phone, "token": code, "template": "metadars-otp"},
                timeout=5,
            )
            resp.raise_for_status()
            return True
        except requests.RequestException:
            logger.error("Failed to send OTP via Kavenegar to %s***%s", phone[:4], phone[-2:])
            return False

    def send_message(self, phone: str, message: str) -> bool:
        return True


def get_sms_provider() -> BaseSMSProvider:
    if settings.SMS_PROVIDER == "kavenegar":
        return KavenegarSMSProvider()
    return ConsoleSMSProvider()