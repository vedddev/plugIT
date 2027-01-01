import os

from errors.exceptions import QuotaExceededError

# Maximum total tokens allowed per API key, unless SMARTLLM_QUOTA_TOKENS is set
QUOTA_LIMIT = 5000


def check_quota(api_key: str, usage_tracker) -> None:
    """
    Check whether the API key has exceeded its token quota.

    Raises:
        HTTPException(429) if the quota has been exceeded.
    """

    usage = usage_tracker.get(api_key)

    total_tokens = usage.get("total_tokens", 0)

    if total_tokens >= int(os.getenv("SMARTLLM_QUOTA_TOKENS") or QUOTA_LIMIT):
        raise QuotaExceededError("Token quota exceeded.")

