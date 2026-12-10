"""Acesso ao schema bpm_lite via SQLAlchemy.

Produção é SQL Server; o mesmo código também roda em PostgreSQL (desenvolvimento local).
"""

from typing import Any

from sqlalchemy import Engine, MetaData, create_engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

# Schema único do sistema novo (decidido pelo Juliano em 10/12/2026): tabelas de controle e,
# no futuro, as procedures refeitas. Nada do sistema fica no dbo.
SCHEMA = "bpm_lite"

# Nomes estáveis para índices e constraints, para as migrações não variarem por banco.
_CONVENCAO_NOMES = {
    "ix": "IX_%(table_name)s_%(column_0_N_name)s",
    "uq": "UQ_%(table_name)s_%(column_0_N_name)s",
    "ck": "CK_%(table_name)s_%(constraint_name)s",
    "fk": "FK_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "PK_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(schema=SCHEMA, naming_convention=_CONVENCAO_NOMES)


class BancoNaoConfigurado(RuntimeError):
    pass


def criar_engine(url: str) -> Engine:
    opcoes: dict[str, Any] = {"pool_pre_ping": True}
    if make_url(url).get_backend_name() == "mssql":
        opcoes["fast_executemany"] = True  # só existe no pyodbc
    return create_engine(url, **opcoes)


def fabrica_de_sessoes(url: str) -> sessionmaker[Session]:
    """Cada repositório abre uma sessão curta por operação (`with fabrica.begin()`)."""
    return sessionmaker(bind=criar_engine(url), expire_on_commit=False)
