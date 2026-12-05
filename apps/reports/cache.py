from collections.abc import Callable
from typing import Any
from django.core.cache import cache

DEFAULT_REPORT_TTL_SECONDS = 300  # 5 minutes


def get_or_set_report_cache(
    *,
    cache_key: str,
    builder: Callable[[], Any],
    timeout: int = DEFAULT_REPORT_TTL_SECONDS,
) -> Any:
    """
    Simple read-through Redis cache for expensive dashboard aggregations.
    """
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    data = builder()
    cache.set(cache_key, data, timeout=timeout)
    return data