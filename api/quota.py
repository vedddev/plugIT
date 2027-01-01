import os
from datetime import datetime, timedelta, timezone

from database.dashboard import key_tokens_since
from errors.exceptions import QuotaExceededError

# Tokens each API key may use per calendar month (UTC), unless SMARTLLM_QUOTA_TOKENS is set
QUOTA_LIMIT = 1_000_000


def check_quota(api_key_id: str, now: datetime | None = None) -> None:
    """Raise ``QuotaExceededError`` if the key has used up this month's tokens.

    Usage is summed from the request log, so it resets without a scheduled job
    and does not depend on Redis.
    """
    month = (now or datetime.now(timezone.utc)).date().replace(day=1)
    used = key_tokens_since(api_key_id, month.isoformat())
    if used >= int(os.getenv("SMARTLLM_QUOTA_TOKENS") or QUOTA_LIMIT):
        resets = (month + timedelta(days=31)).replace(day=1)
        raise QuotaExceededError(f"Monthly token quota exceeded. It resets on {resets.isoformat()} (UTC).")
