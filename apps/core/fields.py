import datetime

import jdatetime
from rest_framework import serializers


class JalaliDateField(serializers.DateField):
    """
    Accepts '1405/08/22' or '1405-08-22' from the RTL frontend and converts to
    datetime.date (Gregorian) for DB storage. Outputs '1405/08/22' in JSON responses.
    """

    def to_representation(self, value: datetime.date) -> str | None:
        if not value:
            return None
        j_date = jdatetime.date.fromgregorian(date=value)
        return j_date.strftime("%Y/%m/%d")

    def to_internal_value(self, data: str) -> datetime.date:
        if isinstance(data, datetime.date):
            return data
        try:
            normalized = str(data).strip().replace("-", "/")
            parts = [int(p) for p in normalized.split("/")]
            if len(parts) != 3:
                raise ValueError
            # If year < 1600, treat as Jalali; otherwise fallback to Gregorian
            if parts[0] < 1600:
                return jdatetime.date(parts[0], parts[1], parts[2]).togregorian()
            return datetime.date(parts[0], parts[1], parts[2])
        except (ValueError, TypeError) as err:
                raise serializers.ValidationError(
                    "فرمت تاریخ باید شمسی (مثال: 1405/08/22) باشد.") from err
