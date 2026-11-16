from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import HealthStatus

router = APIRouter(tags=["Monitoramento"])


@router.get(
    "/health",
    response_model=HealthStatus,
    responses={503: {"model": HealthStatus, "description": "Banco de dados indisponível"}},
)
def health_check(db: Session = Depends(get_db)):
    """Confirma que a API está respondendo e que o PostgreSQL está acessível."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        body = HealthStatus(status="erro", service="converteaqui-api", database="indisponivel")
        return JSONResponse(status_code=503, content=body.model_dump())

    return HealthStatus(status="ok", service="converteaqui-api", database="ok")
