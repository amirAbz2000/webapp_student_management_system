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


class MelipayamakSMSProvider(BaseSMSProvider):
    OTP_URL = "https://rest.payamak-panel.com/api/SendSMS/BaseServiceNumber"
    MESSAGE_URL = "https://rest.payamak-panel.com/api/SendSMS/SendSMS"

    def send_otp(self, phone: str, code: str) -> bool:
        username = (settings.MELIPAYAMAK_USERNAME or "").strip()
        api_key = (settings.MELIPAYAMAK_API_KEY or "").strip()
        body_id_raw = str(settings.MELIPAYAMAK_BODY_ID or "").strip()

        if not (username and api_key and body_id_raw):
            logger.error("Melipayamak settings are incomplete (username/api_key/body_id).")
            return False

        try:
            body_id = int(body_id_raw)
        except ValueError:
            logger.error("Invalid MELIPAYAMAK_BODY_ID value: must be numeric.")
            return False

        payload = {
            "username": username,
            "password": api_key,
            "text": str(code),
            "to": phone,
            "bodyId": body_id,
        }
        try:
            resp = requests.post(self.OTP_URL, json=payload, timeout=10)
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            logger.error(
                "Failed to send OTP via Melipayamak to %s***%s: %s",
                phone[:4],
                phone[-2:],
                type(exc).__name__,
            )
            return False

        if not isinstance(data, dict) or str(data.get("RetStatus")) != "1":
            logger.error(
                "Melipayamak rejected OTP for %s***%s: %s",
                phone[:4],
                phone[-2:],
                data if isinstance(data, dict) else type(data).__name__,
            )
            return False
        return True

    def send_message(self, phone: str, message: str) -> bool:
        username = (settings.MELIPAYAMAK_USERNAME or "").strip()
        api_key = (settings.MELIPAYAMAK_API_KEY or "").strip()
        sender = (settings.MELIPAYAMAK_FROM or "").strip()

        if not (username and api_key and sender):
            logger.warning("Melipayamak send_message skipped: MELIPAYAMAK_FROM is not configured.")
            return False

        payload = {
            "username": username,
            "password": api_key,
            "to": phone,
            "from": sender,
            "text": message,
            "isFlash": False,
        }
        try:
            resp = requests.post(self.MESSAGE_URL, json=payload, timeout=10)
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            logger.error(
                "Failed to send SMS via Melipayamak to %s***%s: %s",
                phone[:4],
                phone[-2:],
                type(exc).__name__,
            )
            return False

        if not isinstance(data, dict) or str(data.get("RetStatus")) != "1":
            logger.error(
                "Melipayamak rejected SMS for %s***%s: %s",
                phone[:4],
                phone[-2:],
                data if isinstance(data, dict) else type(data).__name__,
            )
            return False
        return True


def get_sms_provider() -> BaseSMSProvider:
    provider = (settings.SMS_PROVIDER or "console").strip().lower()
    if provider == "melipayamak":
        return MelipayamakSMSProvider()
    if provider == "kavenegar":
        return KavenegarSMSProvider()
    return ConsoleSMSProvider()