"""Fase 1: schema bpm_lite, usuários e grupos (SQL Server e PostgreSQL)

Revision ID: 0001
Revises:
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.infra.db import SCHEMA
from app.infra.tipos import DataHoraUTC, agora_utc, sql_criar_schema

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

S = SCHEMA


def upgrade() -> None:
    op.execute(sql_criar_schema(op.get_context().dialect.name, S))

    op.create_table(
        "Usuario",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("login", sa.Unicode(200), nullable=False),
        sa.Column("nome", sa.Unicode(200), nullable=False),
        sa.Column("email", sa.Unicode(320)),
        sa.Column("ativo", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("criado_em", DataHoraUTC, nullable=False, server_default=agora_utc()),
        sa.Column("ultimo_login_em", DataHoraUTC),
        sa.PrimaryKeyConstraint("id", name="PK_Usuario"),
        sa.UniqueConstraint("login", name="UQ_Usuario_login"),
        schema=S,
    )
    op.create_table(
        "Grupo",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("nome", sa.Unicode(256), nullable=False),
        sa.Column("criado_em", DataHoraUTC, nullable=False, server_default=agora_utc()),
        sa.PrimaryKeyConstraint("id", name="PK_Grupo"),
        sa.UniqueConstraint("nome", name="UQ_Grupo_nome"),
        schema=S,
    )
    op.create_table(
        "UsuarioGrupo",
        sa.Column("usuario_id", sa.Integer, nullable=False),
        sa.Column("grupo_id", sa.Integer, nullable=False),
        sa.PrimaryKeyConstraint("usuario_id", "grupo_id", name="PK_UsuarioGrupo"),
        sa.ForeignKeyConstraint(
            ["usuario_id"],
            [f"{S}.Usuario.id"],
            name="FK_UsuarioGrupo_usuario_id_Usuario",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["grupo_id"],
            [f"{S}.Grupo.id"],
            name="FK_UsuarioGrupo_grupo_id_Grupo",
            ondelete="CASCADE",
        ),
        schema=S,
    )
    op.create_index("IX_UsuarioGrupo_grupo_id", "UsuarioGrupo", ["grupo_id"], schema=S)


def downgrade() -> None:
    op.drop_table("UsuarioGrupo", schema=S)
    op.drop_table("Grupo", schema=S)
    op.drop_table("Usuario", schema=S)
