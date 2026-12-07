"""Ponto de entrada da API: uvicorn app.main:app"""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from app.api import admin, auth, construtor, deps, pedidos, processos, suporte
from app.config import Ambiente, Settings, get_settings
from app.infra.db import BancoNaoConfigurado
from app.infra.logs import configurar_logs
from app.infra.okta import criar_oauth
from app.infra.persistencia import ArquivoDados

_ALTERA = {"POST", "PUT", "PATCH", "DELETE"}


def arquivo_do_prototipo(caminho: str) -> ArquivoDados:
    """Os repositórios em memória que vão para o arquivo (lidos na hora: os testes os trocam)."""
    return ArquivoDados(
        caminho,
        {
            "usuarios": lambda: deps._repo_memoria,
            "funcoes": lambda: deps._repo_funcoes,
            "acessos": lambda: deps._log_acessos,
            "avisos": lambda: deps._avisos,
            "anexos": lambda: deps._anexos,
            "processos": lambda: processos._repo,
            "lojas": lambda: processos._lojas,
        },
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configurar_logs()

    arquivo = arquivo_do_prototipo(settings.arquivo_dados) if settings.guardar_em_arquivo else None

    @asynccontextmanager
    async def ciclo(_app: FastAPI) -> AsyncIterator[None]:
        if arquivo:
            arquivo.carregar()
        yield

    app = FastAPI(title="Novo BPM", version="0.1.0", lifespan=ciclo)

    if arquivo:

        @app.middleware("http")
        async def _guardar(
            req: Request, seguir: Callable[[Request], Awaitable[Response]]
        ) -> Response:
            resposta = await seguir(req)
            if req.method in _ALTERA or req.url.path.startswith("/auth"):
                arquivo.salvar()  # depois de toda alteração (e de entrar/sair, pelo log)
            return resposta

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
