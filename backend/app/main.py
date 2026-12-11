"""Ponto de entrada da API: uvicorn app.main:app"""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from app.api import admin, atencao, auth, construtor, deps, fontes, pedidos, processos, suporte
from app.catalogo.fontes_banco import RepositorioCatalogoSql
from app.catalogo.simulado import CatalogoSimulado
from app.config import Ambiente, Settings, get_settings
from app.infra.db import BancoNaoConfigurado, fabrica_de_sessoes
from app.infra.exemplos import funcoes_exemplo, processos_exemplo, usuarios_exemplo
from app.infra.logs import configurar_logs
from app.infra.okta import criar_oauth
from app.infra.persistencia import ArquivoDados
from app.infra.processos_banco import RepositorioProcessosSql
from app.infra.registros_banco import RepositorioLojasSql

_ALTERA = {"POST", "PUT", "PATCH", "DELETE"}
INTERVALO_PRAZOS = 300  # segundos entre uma conferência de prazos vencidos e outra
_log = logging.getLogger(__name__)


def completar_exemplos(com_banco: bool = False) -> None:
    """Dados gravados antes de um exemplo novo existir (ex.: o CML.04): entram o processo, as
    pessoas e as funções que faltam. Nada que já está lá é mudado.

    Com o banco, só entram as pessoas das funções de exemplo que estão entrando agora: quem
    foi apagado de propósito não volta sozinho."""
    for p in processos_exemplo():
        processos._repo.incluir_exemplo(p)
    funcoes = deps._repo_funcoes
    ids = {f.id for f in funcoes.listar()}
    novas = [f for f in funcoes_exemplo() if f.id not in ids]
    usuarios = deps._repo_usuarios
    logins = {u.login for u in usuarios.listar()}
    das_novas = {login for f in novas for login in f.membros}
    for u in usuarios_exemplo():
        if u.login not in logins and (not com_banco or u.login in das_novas):
            usuarios.incluir_exemplo(u)
    for f in novas:
        funcoes.incluir_exemplo(f)


def gravar_pedidos(repo: object) -> None:
    """Com banco, grava os pedidos que mudaram (ver `RepositorioProcessosSql`)."""
    gravar: Callable[[], int] | None = getattr(repo, "gravar_pedidos", None)
    if gravar is not None:
        gravar()


async def conferir_prazos(arquivo: ArquivoDados | None) -> None:
    """Job do protótipo: etapas com prazo vencido seguem para "se o prazo vencer, ir para".
    No MVP vira o worker (APScheduler) descrito no CLAUDE.md."""
    while True:
        await asyncio.sleep(INTERVALO_PRAZOS)
        try:
            mudaram = processos.vencer_prazos(
                processos._repo,
                processos._catalogo,
                deps._repo_usuarios,
                deps._repo_funcoes,
            )
            if mudaram:
                _log.info("prazos vencidos: %s", ", ".join(mudaram))
                gravar_pedidos(processos._repo)
                if arquivo:
                    arquivo.salvar()
        except Exception:  # o job não pode morrer por um pedido com problema
            _log.exception("erro ao conferir prazos")


def arquivo_do_prototipo(caminho: str) -> ArquivoDados:
    """Os repositórios em memória que vão para o arquivo (lidos na hora: os testes os trocam).
    Só sem banco: com banco, tudo fica no schema bpm_lite e o arquivo não é lido nem gravado
    (fica como estava, para desligar o banco voltar ao de antes)."""
    return ArquivoDados(
        caminho,
        {
            "usuarios": lambda: deps._repo_usuarios,
            "funcoes": lambda: deps._repo_funcoes,
            "acessos": lambda: deps._log_acessos,
            "avisos": lambda: deps._avisos,
            "anexos": lambda: deps._anexos,
            "emails": lambda: deps._emails,
            "processos": lambda: processos._repo,
            "lojas": lambda: processos._lojas,
            "catalogo": lambda: processos._catalogo.config,
        },
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configurar_logs()

    if settings.database_url is not None:
        sessoes = fabrica_de_sessoes(settings.database_url.get_secret_value())
        deps.usar_banco(sessoes)
        processos._repo = RepositorioProcessosSql(sessoes, processos_exemplo())
        processos._lojas = RepositorioLojasSql(sessoes, processos._lojas._ler)
        processos._catalogo = CatalogoSimulado(RepositorioCatalogoSql(sessoes))
    arquivo = (
        arquivo_do_prototipo(settings.arquivo_dados)
        if settings.guardar_em_arquivo and settings.database_url is None
        else None
    )

    @asynccontextmanager
    async def ciclo(_app: FastAPI) -> AsyncIterator[None]:
        if arquivo and arquivo.carregar():
            completar_exemplos()
        elif settings.database_url is not None:
            completar_exemplos(com_banco=True)
        job = asyncio.create_task(conferir_prazos(arquivo))
        yield
        job.cancel()
        with suppress(asyncio.CancelledError):
            await job

    app = FastAPI(title="BPM lite", version="0.1.0", lifespan=ciclo)

    @app.middleware("http")
    async def _guardar(req: Request, seguir: Callable[[Request], Awaitable[Response]]) -> Response:
        resposta = await seguir(req)
        if req.method in _ALTERA or req.url.path.startswith("/auth"):
            # o repositório em uso (os testes o trocam pelas dependências)
            fabrica = app.dependency_overrides.get(
                processos.get_repo_processos, processos.get_repo_processos
            )
            gravar_pedidos(fabrica())
            if arquivo:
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
    app.include_router(fontes.router)
    app.include_router(atencao.router)
    return app


app = create_app()
