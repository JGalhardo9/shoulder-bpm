"""Dependências comuns das rotas: usuário logado e repositórios."""

from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from pydantic import BaseModel, ValidationError

from app.config import Ambiente, Settings, get_settings
from app.infra.db import get_session
from app.infra.usuarios import PerfilExterno, RepositorioUsuarios, RepositorioUsuariosSql

CHAVE_SESSAO = "usuario"
SettingsDep = Annotated[Settings, Depends(get_settings)]


class UsuarioLogado(BaseModel):
    id: int
    login: str
    nome: str
    email: str | None
    grupos: list[str]
    eh_dev: bool


class _RepositorioUsuariosMemoria:
    """Só para desenvolvimento sem banco configurado: usuários ficam na memória."""

    def __init__(self) -> None:
        self._ids: dict[str, int] = {}

    def sincronizar(self, perfil: PerfilExterno) -> int:
        return self._ids.setdefault(perfil.login, len(self._ids) + 1)


_repo_memoria = _RepositorioUsuariosMemoria()


def get_repositorio_usuarios(settings: SettingsDep) -> Iterator[RepositorioUsuarios]:
    if settings.database_url is None and settings.ambiente == Ambiente.DESENVOLVIMENTO:
        yield _repo_memoria
        return
    for sessao in get_session():
        yield RepositorioUsuariosSql(sessao)


def iniciar_sessao(
    request: Request, perfil: PerfilExterno, repo: RepositorioUsuarios, settings: Settings
) -> UsuarioLogado:
    usuario_id = repo.sincronizar(perfil)
    usuario = UsuarioLogado(
        id=usuario_id,
        login=perfil.login,
        nome=perfil.nome,
        email=perfil.email,
        grupos=list(perfil.grupos),
        eh_dev=settings.grupo_dev in perfil.grupos,
    )
    request.session.clear()
    request.session[CHAVE_SESSAO] = usuario.model_dump()
    return usuario


def usuario_atual(request: Request) -> UsuarioLogado:
    dados: dict[str, Any] | None = request.session.get(CHAVE_SESSAO)
    if not dados:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar")
    try:
        return UsuarioLogado.model_validate(dados)
    except ValidationError:
        # Sessão de uma versão anterior do sistema: pede login de novo
        request.session.clear()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar") from None


def usuario_dev(usuario: Annotated[UsuarioLogado, Depends(usuario_atual)]) -> UsuarioLogado:
    if not usuario.eh_dev:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acesso restrito aos desenvolvedores")
    return usuario


UsuarioDep = Annotated[UsuarioLogado, Depends(usuario_atual)]
RepoUsuariosDep = Annotated[RepositorioUsuarios, Depends(get_repositorio_usuarios)]
