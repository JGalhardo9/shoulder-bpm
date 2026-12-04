"""Ponto de entrada da API: uvicorn app.main:app"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from app.api import admin, auth, construtor, pedidos, processos, suporte
from app.config import Ambiente, Settings, get_settings
from app.infra.db import BancoNaoConfigurado
from app.infra.logs import configurar_logs
from app.infra.okta import criar_oauth


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configurar_logs()

    app = FastAPI(title="Novo BPM", version="0.1.0")
    app.state.oauth = criar_oauth(settings)
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.session_secret.get_secret_value(),
        session_cookie="bpm_sessao",
        max_age=settings.session_max_age_horas * 3600,
        same_site="lax",
        https_only=settings.ambiente != Ambiente.DESENVOLVIMENTO,
    )

    @app.exception_handler(BancoNaoConfigurado)
    def _banco_nao_configurado(_req: Request, erro: BancoNaoConfigurado) -> JSONResponse:
        return JSONResponse({"detail": str(erro)}, status_code=503)

    @app.get("/health", tags=["operação"])
    def health() -> dict[str, str]:
        return {"status": "ok", "ambiente": settings.ambiente.value}

    app.include_router(auth.router)
    app.include_router(processos.router)
    app.include_router(pedidos.router)
    app.include_router(admin.router)
    app.include_router(construtor.router)
    app.include_router(suporte.router)
    return app


app = create_app()
