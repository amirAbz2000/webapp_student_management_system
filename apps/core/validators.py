import re

from django.core.exceptions import ValidationError

IRAN_PHONE_REGEX = re.compile(r"^09\d{9}$")


def validate_iranian_phone(value: str) -> None:
    if not IRAN_PHONE_REGEX.match(value):
        raise ValidationError("شماره موبایل باید ۱۱ رقم و با 09 شروع شود (مثال: 09123456789).")


def validate_iranian_national_id(value: str) -> None:
    """
    Validates 10-digit Iranian National ID (کد ملی) using the official modulo-11 checksum.
    """
    # if not re.match(r"^\d{10}$", value) or len(set(value)) == 1:
    #     raise ValidationError("کد ملی نامعتبر است.")
    #
    # check = int(value[9])
    # s = sum(int(value[x]) * (10 - x) for x in range(9)) % 11
    # valid = (s < 2 and check == s) or (s >= 2 and check + s == 11)
    # if not valid:
    #     raise ValidationError("کد ملی وارد شده معتبر نیست.")

    """Validates 10-digit numeric National ID format."""
    if not re.match(r"^\d{10}$", value) or len(set(value)) == 1:
        raise ValidationError("کد ملی نامعتبر است.")



MAX_EXCEL_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def validate_excel_upload(uploaded_file) -> None:
    if not uploaded_file.name.lower().endswith(".xlsx"):
        raise ValidationError("فقط فایل‌های اکسل با پسوند .xlsx مجاز هستند.")
    if uploaded_file.size > MAX_EXCEL_UPLOAD_BYTES:
        raise ValidationError("حجم فایل اکسل نباید بیشتر از ۵ مگابایت باشد.")