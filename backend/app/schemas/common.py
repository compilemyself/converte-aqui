from pydantic import BaseModel


class HealthStatus(BaseModel):
    """Resposta da verificação de saúde da API."""

    status: str
    service: str
    database: str


class ErrorMessage(BaseModel):
    """Formato das respostas de erro da API."""

    detail: str
