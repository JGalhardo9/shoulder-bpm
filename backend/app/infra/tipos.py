"""Tipos e funções SQL que servem ao SQL Server (produção) e ao PostgreSQL (desenvolvimento local).

O destino é o SQL Server da empresa; o PostgreSQL só existe para desenvolver sem depender dele.
O que é específico de cada banco fica aqui; modelos e migrações continuam iguais nos dois.
"""

from typing import Any

from sqlalchemy import DateTime, LargeBinary
from sqlalchemy.dialects.mssql import DATETIME2, VARBINARY
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.compiler import SQLCompiler
from sqlalchemy.sql.expression import FunctionElement

# Data e hora em UTC, sem fuso: DATETIME2 no SQL Server, TIMESTAMP no PostgreSQL.
DataHoraUTC = DateTime(timezone=False).with_variant(DATETIME2, "mssql")


# Arquivo (bytes): VARBINARY(max) no SQL Server (o IMAGE, padrão de lá, é obsoleto), BYTEA no
# PostgreSQL.
Binario = LargeBinary().with_variant(VARBINARY("max"), "mssql")  # type: ignore[no-untyped-call]


class agora_utc(FunctionElement[Any]):  # noqa: N801  (nome no estilo das funções SQL)
    """Agora, em UTC, calculado pelo banco (valor padrão das colunas de data)."""

    type = DateTime()
    inherit_cache = True


@compiles(agora_utc)
def _agora_utc_padrao(_el: agora_utc, _c: SQLCompiler, **_kw: Any) -> str:
    return "CURRENT_TIMESTAMP"


@compiles(agora_utc, "mssql")
def _agora_utc_mssql(_el: agora_utc, _c: SQLCompiler, **_kw: Any) -> str:
    return "SYSUTCDATETIME()"


@compiles(agora_utc, "postgresql")
def _agora_utc_postgresql(_el: agora_utc, _c: SQLCompiler, **_kw: Any) -> str:
    return "(now() AT TIME ZONE 'utc')"


def sql_criar_schema(dialeto: str, schema: str) -> str:
    """Cria o schema se ainda não existir (cada banco tem a sua forma)."""
    if dialeto == "mssql":
        return f"IF SCHEMA_ID('{schema}') IS NULL EXEC('CREATE SCHEMA [{schema}]')"
    return f'CREATE SCHEMA IF NOT EXISTS "{schema}"'
