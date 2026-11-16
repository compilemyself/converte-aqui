
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.api.v1.router import api_router

app = FastAPI(
    title="ConverteAqui API",
    description=(
        "API REST do ConverteAqui, uma aplicação web para conversão, "
        "compressão e redimensionamento de imagens."
    ),
    version="0.1.0",
)


@app.exception_handler(OperationalError)
async def database_unavailable(request: Request, exc: OperationalError) -> JSONResponse:
    """Responde 503 quando o banco não pode ser acessado, em vez de um erro 500 genérico."""
    return JSONResponse(status_code=503, content={"detail": "Banco de dados indisponível"})


@app.get("/", tags=["Informações"])
async def read_root() -> dict[str, str]:
    "Retorna informações básicas sobre a API."
    return {
        "name": "ConverteAqui API",
        "version": app.version,
        "documentation": "/docs",
    }


app.include_router(api_router)
