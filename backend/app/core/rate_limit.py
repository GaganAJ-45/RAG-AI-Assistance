"""Small single-process request limits for expensive or abuse-prone endpoints."""

from collections import defaultdict
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request, status

from .config import settings

_lock = Lock()
_windows: dict[tuple[str, str], tuple[float, int]] = defaultdict(lambda: (0.0, 0))


def enforce_rate_limit(request: Request, *, bucket: str, limit: int) -> None:
    """Reject a client after a configurable fixed-window request limit."""

    if limit <= 0:
        return
    client_host = request.client.host if request.client else "unknown"
    key = (bucket, client_host)
    now = monotonic()
    with _lock:
        started, count = _windows[key]
        if now - started >= settings.rate_limit_window_seconds:
            started, count = now, 0
        if count >= limit:
            retry_after = max(1, int(settings.rate_limit_window_seconds - (now - started)))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )
        _windows[key] = (started, count + 1)


def reset_rate_limits() -> None:
    """Clear in-memory counters for isolated test processes and local tooling."""

    with _lock:
        _windows.clear()
