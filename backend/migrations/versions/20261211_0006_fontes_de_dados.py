"""Fase 2: Fontes de dados (catálogo de procedures, views, tabelas e funções)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.infra.db import SCHEMA
from app.infra.tipos import DataHoraUTC

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

S = SCHEMA


def upgrade() -> None:
    op.create_table(
        "ProcedureCatalogo",
        sa.Column("nome", sa.Unicode(128), nullable=False),
        sa.Column("habilitada", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("tipo", sa.Unicode(20), nullable=False),
        sa.Column("descricao", sa.Unicode(300), nullable=False),
        sa.Column("parametros", sa.JSON, nullable=False),
        sa.Column("colunas", sa.JSON, nullable=False),
        sa.Column("alterado_por", sa.Unicode(200), nullable=True),
        sa.Column("alterado_em", DataHoraUTC, nullable=True),
        sa.Column("lido_em", DataHoraUTC, nullable=True),
        sa.PrimaryKeyConstraint("nome", name="PK_ProcedureCatalogo"),
        schema=S,
    )


def downgrade() -> None:
    op.drop_table("ProcedureCatalogo", schema=S)
