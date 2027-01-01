import os
from datetime import datetime, timedelta, timezone

from database.dashboard import user_tokens_since
from database.initialization import LEGACY_USER_ID
from errors.exceptions import QuotaExceededError

# Tokens each user's keys may use together per calendar month (UTC), unless SMARTLLM_QUOTA_TOKENS is set
QUOTA_LIMIT = 1_000_000


def check_quota(user_id: str | None, now: datetime | None = None) -> None:
    """Raise ``QuotaExceededError`` if the user has used up this month's tokens.

    Keys from before accounts existed have no user and share one quota.

    Usage is summed from the request log, so it resets without a scheduled job
    and does not depend on Redis.
    """
    month = (now or datetime.now(timezone.utc)).date().replace(day=1)
    used = user_tokens_since(user_id or LEGACY_USER_ID, month.isoformat())
    if used >= int(os.getenv("SMARTLLM_QUOTA_TOKENS") or QUOTA_LIMIT):
        resets = (month + timedelta(days=31)).replace(day=1)
        raise QuotaExceededError(f"Monthly token quota exceeded. It resets on {resets.isoformat()} (UTC).")
