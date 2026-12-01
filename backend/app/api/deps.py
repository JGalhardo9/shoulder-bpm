"""Dependências comuns das rotas: usuário logado e repositórios."""

from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.config import Settings, get_settings
from app.infra.db import get_session
from app.infra.usuarios import PerfilExterno, RepositorioUsuarios, RepositorioUsuariosSql

CHAVE_SESSAO = "usuario"


class UsuarioLogado(BaseModel):
    id: int
    login: str
    nome: str
    email: str | None
    grupos: list[str]
    eh_ti: bool


def get_repositorio_usuarios() -> Iterator[RepositorioUsuarios]:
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
        eh_ti=settings.grupo_ti in perfil.grupos,
    )
    request.session.clear()
    request.session[CHAVE_SESSAO] = usuario.model_dump()
    return usuario


def usuario_atual(request: Request) -> UsuarioLogado:
    dados: dict[str, Any] | None = request.session.get(CHAVE_SESSAO)
    if not dados:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar")
    return UsuarioLogado.model_validate(dados)


def usuario_ti(usuario: Annotated[UsuarioLogado, Depends(usuario_atual)]) -> UsuarioLogado:
    if not usuario.eh_ti:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acesso restrito à TI")
    return usuario


SettingsDep = Annotated[Settings, Depends(get_settings)]
UsuarioDep = Annotated[UsuarioLogado, Depends(usuario_atual)]
RepoUsuariosDep = Annotated[RepositorioUsuarios, Depends(get_repositorio_usuarios)]
