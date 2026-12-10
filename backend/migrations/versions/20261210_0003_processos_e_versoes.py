"""Fase 4: processos, versões, rascunhos e envios para produção

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.infra.db import SCHEMA
from app.infra.tipos import DataHoraUTC, agora_utc

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

S = SCHEMA


def _fk_processo(tabela: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["codigo"], [f"{S}.Processo.codigo"], name=f"FK_{tabela}_codigo_Processo"
    )


def upgrade() -> None:
    op.create_table(
        "Processo",
        sa.Column("codigo", sa.Unicode(20), nullable=False),
        sa.Column("nome", sa.Unicode(200), nullable=False),
        sa.Column("area", sa.Unicode(100), nullable=False, server_default=""),
        sa.Column("criado_em", DataHoraUTC, nullable=False, server_default=agora_utc()),
        sa.Column("apagado_por", sa.Unicode(200)),
        sa.Column("apagado_em", DataHoraUTC),
        sa.Column("versao_homologacao", sa.Integer),
        sa.Column("homologado_por", sa.Unicode(200)),
        sa.Column("homologado_em", DataHoraUTC),
        sa.PrimaryKeyConstraint("codigo", name="PK_Processo"),
        schema=S,
    )
    op.create_table(
        "ProcessoVersao",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("codigo", sa.Unicode(20), nullable=False),
        sa.Column("versao", sa.Integer, nullable=False),
        sa.Column("definicao", sa.JSON, nullable=False),
        sa.Column("publicada", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("ordem_publicacao", sa.Integer),
        sa.Column("rotulo", sa.Unicode(20)),
        sa.Column("publicada_por", sa.Unicode(200)),
        sa.Column("publicada_em", DataHoraUTC),
        sa.Column("homologada", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.PrimaryKeyConstraint("id", name="PK_ProcessoVersao"),
        sa.UniqueConstraint("codigo", "versao", name="UQ_ProcessoVersao_codigo_versao"),
        _fk_processo("ProcessoVersao"),
        schema=S,
    )
    op.create_table(
        "ProcessoRascunho",
        sa.Column("codigo", sa.Unicode(20), nullable=False),
        sa.Column("definicao", sa.JSON, nullable=False),
        sa.Column("salvo_em", DataHoraUTC, nullable=False, server_default=agora_utc()),
        sa.PrimaryKeyConstraint("codigo", name="PK_ProcessoRascunho"),
        _fk_processo("ProcessoRascunho"),
        schema=S,
    )
    op.create_table(
        "EnvioProducao",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("codigo", sa.Unicode(20), nullable=False),
        sa.Column("versao", sa.Integer, nullable=False),
        sa.Column("rotulo", sa.Unicode(20), nullable=False),
        sa.Column("pedido_por", sa.Unicode(200), nullable=False),
        sa.Column("pedido_em", DataHoraUTC, nullable=False),
        sa.Column("mudancas", sa.JSON, nullable=False),
        sa.Column("status", sa.Unicode(20), nullable=False),
        sa.Column("decidido_por", sa.Unicode(200)),
        sa.Column("decidido_em", DataHoraUTC),
        sa.Column("motivo", sa.Unicode(), nullable=False, server_default=""),
        sa.Column("emails", sa.JSON, nullable=False),
        sa.PrimaryKeyConstraint("id", name="PK_EnvioProducao"),
        _fk_processo("EnvioProducao"),
        schema=S,
    )
    op.create_index("IX_EnvioProducao_codigo", "EnvioProducao", ["codigo"], schema=S)


def downgrade() -> None:
    op.drop_table("EnvioProducao", schema=S)
    op.drop_table("ProcessoRascunho", schema=S)
    op.drop_table("ProcessoVersao", schema=S)
    op.drop_table("Processo", schema=S)
