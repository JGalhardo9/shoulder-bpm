"""Fase 5: pedidos, tarefas, histórico e chamadas de procedure

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.infra.db import SCHEMA
from app.infra.tipos import DataHoraUTC, agora_utc

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

S = SCHEMA


def _fk_instancia(tabela: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["protocolo"], [f"{S}.Instancia.protocolo"], name=f"FK_{tabela}_protocolo_Instancia"
    )


def upgrade() -> None:
    op.create_table(
        "Instancia",
        sa.Column("protocolo", sa.Unicode(20), nullable=False),
        sa.Column("processo", sa.Unicode(20), nullable=False),
        sa.Column("versao_processo", sa.Integer, nullable=False),
        sa.Column("solicitante", sa.Unicode(200), nullable=False),
        sa.Column("dados", sa.JSON, nullable=False),
        sa.Column("criada_em", DataHoraUTC, nullable=False),
        sa.Column("status", sa.Unicode(30), nullable=False),
        sa.Column("etapa_atual", sa.Unicode(100)),
        sa.Column("concluida_em", DataHoraUTC),
        sa.Column("teste", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("inicio", sa.Unicode(100)),
        sa.Column("caminho", sa.JSON, nullable=False),
        sa.Column("atualizada_em", DataHoraUTC, nullable=False, server_default=agora_utc()),
        sa.PrimaryKeyConstraint("protocolo", name="PK_Instancia"),
        sa.ForeignKeyConstraint(
            ["processo"], [f"{S}.Processo.codigo"], name="FK_Instancia_processo_Processo"
        ),
        schema=S,
    )
    op.create_index("IX_Instancia_processo", "Instancia", ["processo"], schema=S)
    op.create_index("IX_Instancia_solicitante", "Instancia", ["solicitante"], schema=S)

    op.create_table(
        "Tarefa",
        sa.Column("id", sa.Integer, nullable=False, autoincrement=False),
        sa.Column("protocolo", sa.Unicode(20), nullable=False),
        sa.Column("etapa_id", sa.Unicode(100), nullable=False),
        sa.Column("titulo", sa.Unicode(200), nullable=False),
        sa.Column("responsaveis", sa.JSON, nullable=False),
        sa.Column("responsavel_descricao", sa.Unicode(300), nullable=False),
        sa.Column("criada_em", DataHoraUTC, nullable=False),
        sa.Column("prazo", sa.Date),
        sa.Column("status", sa.Unicode(20), nullable=False),
        sa.Column("decisao", sa.Unicode(20)),
        sa.Column("observacao", sa.Unicode()),
        sa.Column("concluida_por", sa.Unicode(200)),
        sa.Column("concluida_em", DataHoraUTC),
        sa.Column("versao", sa.Integer, nullable=False),
        sa.Column("pegada_por", sa.Unicode(200)),
        sa.Column("pegada_em", DataHoraUTC),
        sa.PrimaryKeyConstraint("id", name="PK_Tarefa"),
        _fk_instancia("Tarefa"),
        schema=S,
    )
    op.create_index("IX_Tarefa_protocolo", "Tarefa", ["protocolo"], schema=S)

    op.create_table(
        "Evento",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("protocolo", sa.Unicode(20), nullable=False),
        sa.Column("ordem", sa.Integer, nullable=False),
        sa.Column("em", DataHoraUTC, nullable=False),
        sa.Column("tipo", sa.Unicode(30), nullable=False),
        sa.Column("titulo", sa.Unicode(300), nullable=False),
        sa.Column("detalhe", sa.Unicode()),
        sa.Column("usuario", sa.Unicode(200)),
        sa.Column("etapa_id", sa.Unicode(100)),
        sa.PrimaryKeyConstraint("id", name="PK_Evento"),
        _fk_instancia("Evento"),
        schema=S,
    )
    op.create_index("IX_Evento_protocolo", "Evento", ["protocolo"], schema=S)

    op.create_table(
        "ExecucaoAutomacao",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("protocolo", sa.Unicode(20), nullable=False),
        sa.Column("ordem", sa.Integer, nullable=False),
        sa.Column("em", DataHoraUTC, nullable=False),
        sa.Column("etapa_id", sa.Unicode(100), nullable=False),
        sa.Column("etapa_titulo", sa.Unicode(200), nullable=False),
        sa.Column("procedure", sa.Unicode(256), nullable=False),
        sa.Column("parametros", sa.JSON, nullable=False),
        sa.Column("sucesso", sa.Boolean, nullable=False),
        sa.Column("linhas", sa.JSON, nullable=False),
        sa.Column("erro", sa.Unicode()),
        sa.Column("duracao_ms", sa.Integer, nullable=False),
        sa.PrimaryKeyConstraint("id", name="PK_ExecucaoAutomacao"),
        _fk_instancia("ExecucaoAutomacao"),
        schema=S,
    )
    op.create_index("IX_ExecucaoAutomacao_protocolo", "ExecucaoAutomacao", ["protocolo"], schema=S)


def downgrade() -> None:
    for tabela in ("ExecucaoAutomacao", "Evento", "Tarefa", "Instancia"):
        op.drop_table(tabela, schema=S)
