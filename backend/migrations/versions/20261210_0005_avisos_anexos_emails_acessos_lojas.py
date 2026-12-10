"""Fase 6: avisos, anexos, e-mails, log de acessos e lojas do BPM

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.infra.db import SCHEMA
from app.infra.tipos import Binario, DataHoraUTC

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

S = SCHEMA


def upgrade() -> None:
    op.create_table(
        "Aviso",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("login", sa.Unicode(200), nullable=False),
        sa.Column("tipo", sa.Unicode(30), nullable=False),
        sa.Column("titulo", sa.Unicode(300), nullable=False),
        sa.Column("texto", sa.Unicode(), nullable=False),
        sa.Column("protocolo", sa.Unicode(20), nullable=False),
        sa.Column("em", DataHoraUTC, nullable=False),
        sa.Column("lido", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.PrimaryKeyConstraint("id", name="PK_Aviso"),
        schema=S,
    )
    op.create_index("IX_Aviso_login", "Aviso", ["login"], schema=S)
    op.create_table(
        "Anexo",
        sa.Column("id", sa.Unicode(40), nullable=False),
        sa.Column("nome", sa.Unicode(260), nullable=False),
        sa.Column("tipo", sa.Unicode(100), nullable=False),
        sa.Column("conteudo", Binario, nullable=False),
        sa.Column("enviado_por", sa.Unicode(200), nullable=False),
        sa.Column("em", DataHoraUTC, nullable=False),
        sa.PrimaryKeyConstraint("id", name="PK_Anexo"),
        schema=S,
    )
    op.create_table(
        "Email",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("para", sa.JSON, nullable=False),
        sa.Column("assunto", sa.Unicode(300), nullable=False),
        sa.Column("texto", sa.Unicode(), nullable=False),
        sa.Column("protocolo", sa.Unicode(20)),
        sa.Column("link", sa.Unicode(300)),
        sa.Column("em", DataHoraUTC, nullable=False),
        sa.Column("situacao", sa.Unicode(30), nullable=False),
        sa.Column("erro", sa.Unicode(500)),
        sa.Column("desviado_para", sa.Unicode(320)),
        sa.PrimaryKeyConstraint("id", name="PK_Email"),
        schema=S,
    )
    op.create_table(
        "Acesso",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("login", sa.Unicode(200), nullable=False),
        sa.Column("nome", sa.Unicode(200), nullable=False),
        sa.Column("resultado", sa.Unicode(20), nullable=False),
        sa.Column("origem", sa.Unicode(60), nullable=False),
        sa.Column("ip", sa.Unicode(60)),
        sa.Column("em", DataHoraUTC, nullable=False),
        sa.PrimaryKeyConstraint("id", name="PK_Acesso"),
        schema=S,
    )
    op.create_table(
        "Loja",
        sa.Column("codigo", sa.Unicode(30), nullable=False),
        sa.Column("origem", sa.Unicode(10), nullable=False),
        sa.Column("nome", sa.Unicode(80)),
        sa.Column("marca", sa.Unicode(60)),
        sa.Column("apagada", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("criada_por", sa.Unicode(200)),
        sa.Column("criada_em", DataHoraUTC),
        sa.PrimaryKeyConstraint("codigo", name="PK_Loja"),
        schema=S,
    )


def downgrade() -> None:
    for tabela in ("Loja", "Acesso", "Email", "Anexo", "Aviso"):
        op.drop_table(tabela, schema=S)
