from collections.abc import Generator
from threading import BoundedSemaphore

from fastapi import HTTPException

_processing_slots = BoundedSemaphore(1)


def acquire_processing_slot() -> Generator[None, None, None]:
    if not _processing_slots.acquire(blocking=False):
        raise HTTPException(
            status_code=503,
            detail="O servidor está processando outra imagem. Tente novamente em instantes.",
            headers={"Retry-After": "10"},
        )
    try:
        yield
    finally:
        _processing_slots.release()