"""Fase 1b: acesso, subfunção e histórico dos usuários; funções e membros

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.infra.db import SCHEMA
from app.infra.tipos import DataHoraUTC, agora_utc

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

S = SCHEMA


def upgrade() -> None:
    op.add_column(
        "Usuario",
        sa.Column("perfil", sa.Unicode(20), nullable=False, server_default="usuario"),
        schema=S,
    )
    op.add_column("Usuario", sa.Column("marcas", sa.JSON), schema=S)
    op.add_column("Usuario", sa.Column("lojas", sa.JSON), schema=S)
    op.add_column("Usuario", sa.Column("cadastrado_por", sa.Unicode(200)), schema=S)

    op.create_table(
        "UsuarioEvento",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("em", DataHoraUTC, nullable=False, server_default=agora_utc()),
        sa.Column("por", sa.Unicode(200), nullable=False),
        sa.Column("alvo", sa.Unicode(320), nullable=False),
        sa.Column("acao", sa.Unicode(30), nullable=False),
        sa.Column("perfil", sa.Unicode(20), nullable=False),
        sa.Column("marcas", sa.JSON),
        sa.Column("lojas", sa.JSON),
        sa.PrimaryKeyConstraint("id", name="PK_UsuarioEvento"),
        schema=S,
    )

    op.create_table(
        "Funcao",
        sa.Column("id", sa.Unicode(60), nullable=False),
        sa.Column("nome", sa.Unicode(60), nullable=False),
        sa.Column("tem_subfuncao", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("criada_por", sa.Unicode(200)),
        sa.Column("criada_em", DataHoraUTC, nullable=False, server_default=agora_utc()),
        sa.PrimaryKeyConstraint("id", name="PK_Funcao"),
        sa.UniqueConstraint("nome", name="UQ_Funcao_nome"),
        schema=S,
    )
    op.create_table(
        "FuncaoMembro",
        sa.Column("funcao_id", sa.Unicode(60), nullable=False),
        sa.Column("login", sa.Unicode(200), nullable=False),
        sa.PrimaryKeyConstraint("funcao_id", "login", name="PK_FuncaoMembro"),
        sa.ForeignKeyConstraint(
            ["funcao_id"],
            [f"{S}.Funcao.id"],
            name="FK_FuncaoMembro_funcao_id_Funcao",
            ondelete="CASCADE",
        ),
        schema=S,
    )
    op.create_index("IX_FuncaoMembro_login", "FuncaoMembro", ["login"], schema=S)


def downgrade() -> None:
    op.drop_table("FuncaoMembro", schema=S)
    op.drop_table("Funcao", schema=S)
    op.drop_table("UsuarioEvento", schema=S)
    for coluna in ("cadastrado_por", "lojas", "marcas"):
        op.drop_column("Usuario", coluna, schema=S)
    # no SQL Server o valor padrão é uma constraint e precisa sair antes da coluna
    op.drop_column("Usuario", "perfil", schema=S, mssql_drop_default=True)
