from collections.abc import Generator
from threading import BoundedSemaphore

from fastapi import HTTPException

# o semáforo limita o processamento simultâneo neste processo, protegendo memória e CPU em operações pesadas
#  ele não coordena múltiplos workers.
_processing_slots = BoundedSemaphore(1)


# a dependência reserva uma vaga durante a requisição e a libera no finally, inclusive quando o processamento falha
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