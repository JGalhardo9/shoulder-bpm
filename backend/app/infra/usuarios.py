"""Sincronização de usuários e grupos vindos do Okta."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infra.modelos import Grupo, Usuario


@dataclass(frozen=True)
class PerfilExterno:
    """O que o provedor de identidade diz sobre a pessoa no login."""

    login: str
    nome: str
    email: str | None
    grupos: tuple[str, ...]


class RepositorioUsuarios(Protocol):
    def sincronizar(self, perfil: PerfilExterno) -> int:
        """Grava ou atualiza o usuário e seus grupos; devolve o id do usuário."""
        ...


class RepositorioUsuariosSql:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def sincronizar(self, perfil: PerfilExterno) -> int:
        s = self._sessao
        usuario = s.scalar(select(Usuario).where(Usuario.login == perfil.login))
        if usuario is None:
            usuario = Usuario(login=perfil.login, nome=perfil.nome)
            s.add(usuario)
        usuario.nome = perfil.nome
        usuario.email = perfil.email
        usuario.ativo = True
        usuario.ultimo_login_em = datetime.now(UTC).replace(tzinfo=None)

        nomes = sorted(set(perfil.grupos))
        existentes = (
            {g.nome: g for g in s.scalars(select(Grupo).where(Grupo.nome.in_(nomes)))}
            if nomes
            else {}
        )
        grupos = []
        for nome in nomes:
            grupo = existentes.get(nome)
            if grupo is None:
                grupo = Grupo(nome=nome)
                s.add(grupo)
            grupos.append(grupo)
        usuario.grupos = grupos

        s.commit()
        return usuario.id
