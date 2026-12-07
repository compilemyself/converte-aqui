from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException


# implementa uma janela deslizante em memória para limitar ações por escopo e usuário
# o controle é local a cada processo, não compartilhado entre workers.
class SlidingWindowRateLimiter:
    def __init__(self, max_keys: int = 4096):
        self._events: OrderedDict[tuple[str, str], deque[float]] = OrderedDict()
        self._lock = Lock()
        self._max_keys = max_keys

    def check(self, scope: str, identifier: str, limit: int, window_seconds: int) -> None:
        now = monotonic()
        key = (scope, identifier)

        with self._lock:
            events = self._events.setdefault(key, deque())
            while events and now - events[0] >= window_seconds:
                events.popleft()

            if len(events) >= limit:
                retry_after = max(1, ceil(window_seconds - (now - events[0])))
                raise HTTPException(
                    status_code=429,
                    detail="Muitas solicitações. Tente novamente mais tarde.",
                    headers={"Retry-After": str(retry_after)},
                )

            events.append(now)
            self._events.move_to_end(key)

            if len(self._events) > self._max_keys:
                self._events.popitem(last=False)


rate_limiter = SlidingWindowRateLimiter()