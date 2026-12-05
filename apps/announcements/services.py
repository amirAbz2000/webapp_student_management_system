# apps/announcements/services.py
import openpyxl
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.accounts.models import User, UserRole
from apps.announcements.models import AnnouncementBatch, CallTask, CallTaskStatus
from apps.core.validators import IRAN_PHONE_REGEX, validate_excel_upload, validate_iranian_phone


def _normalize_iranian_phone(raw: object) -> str | None:
    """Normalizes '9123456789' or '09123456789' from Excel cells into '09xxxxxxxxx'."""
    if raw is None:
        return None
    digits = "".join(ch for ch in str(raw).strip() if ch.isdigit())
    if len(digits) == 10 and digits.startswith("9"):
        digits = "0" + digits
    return digits if IRAN_PHONE_REGEX.match(digits) else None


@transaction.atomic
def create_single_call_task(
    *,
    manager: User,
    title: str,
    target_phone: str,
    student_name: str = "",
    suggested_minutes: int = 5,
    suggested_price_toman: int = 0,
) -> CallTask:
    if manager.role not in {UserRole.SUPPORT_MANAGER, UserRole.GENERAL_MANAGER}:
        raise PermissionDenied("فقط مدیر پشتیبانی مجاز به ایجاد وظیفه تماس است.")

    validate_iranian_phone(target_phone)
    batch = AnnouncementBatch.objects.create(
        title=title,
        created_by=manager,
        suggested_minutes=suggested_minutes,
        suggested_price_toman=suggested_price_toman,
    )
    return CallTask.objects.create(
        batch=batch,
        target_phone=target_phone,
        student_name=student_name,
        suggested_minutes=suggested_minutes,
        suggested_price_toman=suggested_price_toman,
    )


@transaction.atomic
def create_call_tasks_from_excel(
    *,
    manager: User,
    title: str,
    excel_file,
    suggested_minutes: int = 5,
    suggested_price_toman: int = 0,
    description: str = "",
) -> dict:
    """
    Expects an .xlsx sheet where Column A = phone number, optional Column B = student name.
    Skips header row if Column A is not a valid phone number.
    Stores original file via S3-compatible FileField storage.
    """
    if manager.role not in {UserRole.SUPPORT_MANAGER, UserRole.GENERAL_MANAGER}:
        raise PermissionDenied("فقط مدیر پشتیبانی مجاز به بارگذاری فایل اطلاع‌رسانی است.")

    validate_excel_upload(excel_file)

    wb = openpyxl.load_workbook(excel_file, read_only=True, data_only=True)
    ws = wb.active

    rows_to_create: list[CallTask] = []
    skipped_rows = 0
    seen_phones: set[str] = set()

    batch = AnnouncementBatch.objects.create(
        title=title,
        description=description,
        source_file=excel_file,
        created_by=manager,
        suggested_minutes=suggested_minutes,
        suggested_price_toman=suggested_price_toman,
    )

    for idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if not row or row[0] is None:
            continue
        phone = _normalize_iranian_phone(row[0])
        if not phone:
            # Ignore header row without counting as malformed data
            if idx > 1:
                skipped_rows += 1
            continue
        if phone in seen_phones:
            continue
        seen_phones.add(phone)

        name = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
        rows_to_create.append(
            CallTask(
                batch=batch,
                target_phone=phone,
                student_name=name[:150],
                suggested_minutes=suggested_minutes,
                suggested_price_toman=suggested_price_toman,
            )
        )

    wb.close()

    if not rows_to_create:
        raise ValidationError({"file": "هیچ شماره موبایل معتبری در ستون اول فایل اکسل یافت نشد."})

    CallTask.objects.bulk_create(rows_to_create, batch_size=500)
    return {
        "batch_id": batch.id,
        "created_count": len(rows_to_create),
        "skipped_count": skipped_rows,
    }


@transaction.atomic
def claim_call_task(*, supporter: User, task_id: int) -> CallTask:
    """Concurrency-safe open -> mine transition."""
    if supporter.role != UserRole.SUPPORTER:
        raise PermissionDenied("فقط پشتیبان می‌تواند وظیفه تماس را بردارد.")

    task = CallTask.objects.select_for_update().filter(id=task_id).first()
    if not task:
        raise ValidationError({"detail": "وظیفه تماس یافت نشد."})

    if task.status != CallTaskStatus.OPEN:
        raise ValidationError({"detail": "این تماس قبلاً توسط پشتیبان دیگری برداشته یا تکمیل شده است."})

    task.assigned_supporter = supporter
    task.status = CallTaskStatus.MINE
    task.claimed_at = timezone.now()
    task.save(update_fields=["assigned_supporter", "status", "claimed_at", "updated_at"])
    return task


@transaction.atomic
def complete_call_task(
    *,
    supporter: User,
    task_id: int,
    actual_minutes: int,
    outcome_note: str = "",
) -> CallTask:
    """mine -> done transition."""
    task = CallTask.objects.select_for_update().filter(id=task_id).first()
    if not task:
        raise ValidationError({"detail": "وظیفه تماس یافت نشد."})

    if task.assigned_supporter_id != supporter.id or task.status != CallTaskStatus.MINE:
        raise PermissionDenied("فقط پشتیبان مسئول این تماس می‌تواند آن را تکمیل کند.")

    task.status = CallTaskStatus.DONE
    task.actual_minutes = actual_minutes
    task.outcome_note = outcome_note
    task.completed_at = timezone.now()
    task.save(update_fields=["status", "actual_minutes", "outcome_note", "completed_at", "updated_at"])
    return task