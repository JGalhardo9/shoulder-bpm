"""As tabelas do schema bpm_lite servem ao SQL Server (produção) e ao PostgreSQL, sem banco."""

import pytest
from sqlalchemy import make_url
from sqlalchemy.engine import Dialect
from sqlalchemy.schema import CreateTable

from app.infra import modelos
from app.infra.db import SCHEMA, Base
from app.infra.tipos import sql_criar_schema

_ = modelos  # registra as tabelas


def _dialeto(url: str) -> Dialect:
    return make_url(url).get_dialect()()


def _ddl(dialeto: Dialect) -> str:
    return "\n".join(
        str(CreateTable(t).compile(dialect=dialeto)) for t in Base.metadata.sorted_tables
    )


def test_schema_unico_fora_do_dbo() -> None:
    assert SCHEMA == "bpm_lite"
    assert {t.schema for t in Base.metadata.tables.values()} == {"bpm_lite"}


def test_sql_server_usa_tipos_proprios() -> None:
    ddl = _ddl(_dialeto("mssql+pyodbc://"))
    assert "NVARCHAR(200)" in ddl and "DATETIME2" in ddl and "SYSUTCDATETIME()" in ddl
    assert "bpm_lite.[Usuario]" in ddl
    assert "NTEXT" not in ddl and "NVARCHAR(max)" in ddl  # NTEXT e IMAGE são obsoletos
    assert "IMAGE" not in ddl and "VARBINARY(max)" in ddl


def test_postgresql_usa_equivalentes() -> None:
    ddl = _ddl(_dialeto("postgresql+psycopg://"))
    assert "TIMESTAMP WITHOUT TIME ZONE" in ddl and "now() AT TIME ZONE 'utc'" in ddl
    assert "DATETIME2" not in ddl and "SYSUTCDATETIME" not in ddl


@pytest.mark.parametrize(
    ("dialeto", "esperado"),
    [
        ("mssql", "IF SCHEMA_ID('bpm_lite') IS NULL EXEC('CREATE SCHEMA [bpm_lite]')"),
        ("postgresql", 'CREATE SCHEMA IF NOT EXISTS "bpm_lite"'),
    ],
)
def test_criar_schema_por_banco(dialeto: str, esperado: str) -> None:
    assert sql_criar_schema(dialeto, SCHEMA) == esperado
