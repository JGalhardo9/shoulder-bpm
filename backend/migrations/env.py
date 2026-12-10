from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.config import get_settings
from app.infra import modelos  # noqa: F401  (registra as tabelas no metadata)
from app.infra.db import SCHEMA, Base
from app.infra.tipos import sql_criar_schema

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
# Sem banco (modo offline, --sql): gera o SQL do banco pedido em -x banco=mssql|postgresql
_OFFLINE = {"mssql": "mssql+pyodbc://", "postgresql": "postgresql+psycopg://"}


def _url() -> str:
    url = get_settings().database_url
    if url is None:
        banco = context.get_x_argument(as_dictionary=True).get("banco", "mssql")
        return _OFFLINE[banco]
    return url.get_secret_value()


def run_migrations_offline() -> None:
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        version_table_schema=SCHEMA,
        include_schemas=True,
    )
    with context.begin_transaction():
        context.execute(sql_criar_schema(context.get_context().dialect.name, SCHEMA))
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(_url())
    with engine.connect() as conexao:
        # O schema precisa existir antes da tabela de versão do Alembic
        conexao.exec_driver_sql(sql_criar_schema(conexao.dialect.name, SCHEMA))
        conexao.commit()
        context.configure(
            connection=conexao,
            target_metadata=target_metadata,
            version_table_schema=SCHEMA,
            include_schemas=True,
            include_name=lambda nome, tipo, _p: tipo != "schema" or nome == SCHEMA,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
