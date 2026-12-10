"""Tabelas do schema bpm_lite.

Cada fase acrescenta as suas tabelas aqui e numa migração Alembic nova. Só tipos que servem ao
SQL Server e ao PostgreSQL (`infra/tipos.py`): Unicode (NVARCHAR no SQL Server), DataHoraUTC
(DATETIME2) e agora_utc() como valor padrão.
Fase 1: usuários e grupos, sincronizados do Okta a cada login.
Fase 1b: o resto da tela Usuários (acesso, subfunção, histórico) e as funções.
"""

from datetime import datetime

from sqlalchemy import JSON, Boolean, ForeignKey, Unicode, false, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infra.db import SCHEMA, Base
from app.infra.tipos import DataHoraUTC, agora_utc


class Usuario(Base):
    __tablename__ = "Usuario"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(Unicode(200), unique=True)
    nome: Mapped[str] = mapped_column(Unicode(200))
    email: Mapped[str | None] = mapped_column(Unicode(320))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())
    ultimo_login_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    # tela Usuários (fase 1b): acesso, subfunção e quem cadastrou (None = entrou pelo login)
    perfil: Mapped[str] = mapped_column(Unicode(20), server_default="usuario")
    marcas: Mapped[list[str] | None] = mapped_column(JSON)
    lojas: Mapped[list[str] | None] = mapped_column(JSON)
    cadastrado_por: Mapped[str | None] = mapped_column(Unicode(200))

    grupos: Mapped[list["Grupo"]] = relationship(secondary=f"{SCHEMA}.UsuarioGrupo")


class Grupo(Base):
    __tablename__ = "Grupo"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(Unicode(256), unique=True)
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())


class UsuarioGrupo(Base):
    __tablename__ = "UsuarioGrupo"

    usuario_id: Mapped[int] = mapped_column(
        ForeignKey(f"{SCHEMA}.Usuario.id", ondelete="CASCADE"), primary_key=True
    )
    grupo_id: Mapped[int] = mapped_column(
        ForeignKey(f"{SCHEMA}.Grupo.id", ondelete="CASCADE"), primary_key=True, index=True
    )


# Fase 1b (10/12/2026): o que a tela Usuários guarda, o histórico dela e as funções.
# marcas e lojas (a subfunção) são listas curtas de códigos: JSON (NVARCHAR(max) no SQL Server).


class UsuarioEvento(Base):
    """Histórico da tela Usuários: quem cadastrou, mudou o acesso, a subfunção, removeu."""

    __tablename__ = "UsuarioEvento"

    id: Mapped[int] = mapped_column(primary_key=True)
    em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())
    por: Mapped[str] = mapped_column(Unicode(200))
    alvo: Mapped[str] = mapped_column(Unicode(320))
    acao: Mapped[str] = mapped_column(Unicode(30))
    perfil: Mapped[str] = mapped_column(Unicode(20))
    marcas: Mapped[list[str] | None] = mapped_column(JSON)
    lojas: Mapped[list[str] | None] = mapped_column(JSON)


class FuncaoBanco(Base):
    """Função (papel nos processos): cada raia do desenho é uma função."""

    __tablename__ = "Funcao"

    id: Mapped[str] = mapped_column(Unicode(60), primary_key=True)
    nome: Mapped[str] = mapped_column(Unicode(60), unique=True)
    tem_subfuncao: Mapped[bool] = mapped_column(Boolean, server_default=false())
    criada_por: Mapped[str | None] = mapped_column(Unicode(200))
    criada_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())

    membros: Mapped[list["FuncaoMembro"]] = relationship(cascade="all, delete-orphan")


class FuncaoMembro(Base):
    __tablename__ = "FuncaoMembro"

    funcao_id: Mapped[str] = mapped_column(
        ForeignKey(f"{SCHEMA}.Funcao.id", ondelete="CASCADE"), primary_key=True
    )
    login: Mapped[str] = mapped_column(Unicode(200), primary_key=True, index=True)
