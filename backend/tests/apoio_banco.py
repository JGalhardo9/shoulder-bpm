"""Bancos para os testes: SQLite em memória (sem servidor, também na CI) ou um PostgreSQL.

`BPM_TESTE_PROCESSOS=sqlite` (ou `postgres`, com `BPM_TESTE_BANCO_URL`) faz a suíte inteira usar
o repositório de processos do banco no lugar do da memória: as mesmas regras, testadas nos dois,
e cada gravação dos pedidos é conferida relendo o banco (`RepositorioConferido`).
O PostgreSQL usa o schema `bpm_lite_teste`, recriado a cada uso (o `bpm_lite` não é tocado).
"""

import os
from collections.abc import Iterable
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.construtor.definicao import Processo
from app.infra import modelos
from app.infra.db import SCHEMA, Base
from app.infra.processos_banco import RepositorioProcessosSql
from app.infra.processos_memoria import RepositorioProcessosMemoria

_ = modelos  # registra as tabelas
SCHEMA_TESTE = f"{SCHEMA}_teste"


def sqlite() -> sessionmaker[Session]:
    # uma conexão só, usada pelas threads do servidor de teste
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _anexar(conexao: Any, _registro: Any) -> None:
        conexao.execute(f"ATTACH DATABASE ':memory:' AS {SCHEMA}")

    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


_postgres: Engine | None = None


def postgres() -> sessionmaker[Session]:
    """Schema de teste zerado (as tabelas são esvaziadas, não recriadas, para ser rápido)."""
    global _postgres
    if _postgres is None:
        _postgres = create_engine(os.environ["BPM_TESTE_BANCO_URL"]).execution_options(
            schema_translate_map={SCHEMA: SCHEMA_TESTE}
        )
        with _postgres.begin() as c:
            c.execute(text(f'DROP SCHEMA IF EXISTS "{SCHEMA_TESTE}" CASCADE'))
            c.execute(text(f'CREATE SCHEMA "{SCHEMA_TESTE}"'))
        Base.metadata.create_all(_postgres)
    with _postgres.begin() as c:
        tabelas = ", ".join(f'"{SCHEMA_TESTE}"."{t.name}"' for t in Base.metadata.sorted_tables)
        c.execute(text(f"TRUNCATE {tabelas} RESTART IDENTITY CASCADE"))
    return sessionmaker(bind=_postgres, expire_on_commit=False)


class RepositorioConferido(RepositorioProcessosSql):
    """Nos testes: cada gravação dos pedidos é conferida lendo tudo de novo do banco."""

    def gravar_pedidos(self) -> int:
        gravados = super().gravar_pedidos()
        relido = RepositorioProcessosSql(self._sessoes)
        for protocolo, i in self._instancias.items():
            r = relido._instancias.get(protocolo)
            if r != i:
                diferente = {
                    k: (getattr(i, k), getattr(r, k, None))
                    for k in vars(i)
                    if r is None or getattr(r, k) != getattr(i, k)
                }
                raise AssertionError(f"o banco devolveu {protocolo} diferente: {diferente}")
        assert relido._proxima_tarefa <= self._proxima_tarefa
        assert relido._proximo_protocolo <= self._proximo_protocolo
        return gravados


def novo_repo_processos(processos: Iterable[Processo]) -> RepositorioProcessosMemoria:
    """O repositório de processos dos testes (memória, salvo `BPM_TESTE_PROCESSOS`)."""
    banco = os.environ.get("BPM_TESTE_PROCESSOS", "")
    if banco == "sqlite":
        return RepositorioConferido(sqlite(), processos)
    if banco == "postgres":
        return RepositorioConferido(postgres(), processos)
    return RepositorioProcessosMemoria(list(processos))
