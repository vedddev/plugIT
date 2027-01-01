import time
from typing import Callable, TypeVar

from errors.exceptions import RequestRejectedError

T = TypeVar("T")

# Reported as a bad request, but caused by this gateway's key, credit or model list.
SETUP_PROBLEMS = ("API_KEY_INVALID", "model_decommissioned", "credit balance is too low")


def _status(error: Exception) -> int | None:
    """HTTP status of an OpenAI-style (``status_code``) or Gemini (``code``) error."""
    status = getattr(error, "status_code", None) or getattr(error, "code", None)
    return status if isinstance(status, int) else None


def _rejection(error: Exception) -> RequestRejectedError | None:
    """``error`` as a rejection, if the provider blames the request itself."""
    if isinstance(error, RequestRejectedError):
        return error
    if _status(error) not in (400, 422):
        return None
    if any(problem in f"{error} {getattr(error, 'code', '')}" for problem in SETUP_PROBLEMS):
        return None
    body = getattr(error, "body", None)
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        body = body["error"]  # Anthropic wraps the details once more.
    detail = (body.get("message") if isinstance(body, dict) else None) or getattr(error, "message", None) or "no details given"
    return RequestRejectedError(f"The provider rejected this request: {str(detail)[:300]}")


def _can_retry(error: Exception) -> bool:
    status = _status(error)
    return status is None or status >= 500 or status in (408, 409, 429)


class RetryExecutor:
    """
    Retries temporary failures with exponential backoff.

    Raises ``RequestRejectedError`` at once if the request itself is at fault.
    """

    def __init__(
        self,
        retries: int = 3,
        delay: float = 1.0,
        backoff: float = 2.0,
        exceptions: tuple = (Exception,),
    ):
        self.retries = retries
        self.delay = delay
        self.backoff = backoff
        self.exceptions = exceptions

    def run(self, func: Callable[..., T], *args, **kwargs) -> T:

        current_delay = self.delay
        last_exception = None

        for attempt in range(1, self.retries + 1):

            try:
                return func(*args, **kwargs)

            except self.exceptions as e:

                rejection = _rejection(e)
                if rejection is not None:
                    raise rejection from e

                last_exception = e

                print(
                    f"[Retry] Attempt {attempt}/{self.retries} failed."
                )

                if attempt == self.retries or not _can_retry(e):
                    break

                print(
                    f"[Retry] Waiting {current_delay:.1f}s..."
                )

                time.sleep(current_delay)

                current_delay *= self.backoff

        raise last_exception