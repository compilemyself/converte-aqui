from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.api.v1.router import api_router
from app.core.config import settings

production = settings.environment == "production"

app = FastAPI(
    title="ConverteAqui API",
    description=(
        "API REST do ConverteAqui, uma aplicação web para conversão, "
        "compressão e redimensionamento de imagens."
    ),
    version="0.1.0",
    docs_url=None if production else "/docs",
    redoc_url=None if production else "/redoc",
    openapi_url=None if production else "/openapi.json",
)


# aplica cabeçalhos defensivos ("security headers") em todas as respostas, sem espalhar a mesma configuração pelos endpoints.
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if production and request.headers.get("x-forwarded-proto") == "https":
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )
    return response


@app.exception_handler(OperationalError)
async def database_unavailable(request: Request, exc: OperationalError) -> JSONResponse:
    """Responde 503 quando o banco não pode ser acessado, em vez de um erro 500 genérico."""
    return JSONResponse(status_code=503, content={"detail": "Banco de dados indisponível"})


@app.get("/", tags=["Informações"])
async def read_root() -> dict[str, str]:
    "Retorna informações básicas sobre a API."
    result = {
        "name": "ConverteAqui API",
        "version": app.version,
    }
    if not production:
        result["documentation"] = "/docs"
    return result


app.include_router(api_router)