import pytest
from fastapi import HTTPException

from app.core.rate_limit import SlidingWindowRateLimiter


def test_rate_limiter_rejects_requests_after_limit():
    limiter = SlidingWindowRateLimiter()
    limiter.check("login", "user@example.com", limit=2, window_seconds=60)
    limiter.check("login", "user@example.com", limit=2, window_seconds=60)

    with pytest.raises(HTTPException) as error:
        limiter.check("login", "user@example.com", limit=2, window_seconds=60)

    assert error.value.status_code == 429
    assert int(error.value.headers["Retry-After"]) > 0
