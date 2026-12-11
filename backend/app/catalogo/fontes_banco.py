"""Fontes de dados no schema bpm_lite (tabela `ProcedureCatalogo`).

Mesma interface e mesmas regras da versão em memória; cada leitura vai ao banco, para que
mais de uma API veja a mesma decisão da TI.
"""

from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.catalogo.fontes import ItemCatalogo, RepositorioCatalogoMemoria
from app.infra.modelos import ProcedureCatalogoBanco


def _para_banco(d: datetime | None) -> datetime | None:
    return d.astimezone(UTC).replace(tzinfo=None) if d else None


def _do_banco(d: datetime | None) -> datetime | None:
    return d.replace(tzinfo=UTC) if d else None


def _item(x: ProcedureCatalogoBanco) -> ItemCatalogo:
    return ItemCatalogo(
        nome=x.nome,
        habilitada=x.habilitada,
        tipo=x.tipo,
        descricao=x.descricao,
        parametros=tuple(x.parametros or ()),
        colunas=tuple(x.colunas or ()),
        alterado_por=x.alterado_por,
        alterado_em=_do_banco(x.alterado_em),
        lido_em=_do_banco(x.lido_em),
    )


def gravar_item(s: Session, item: ItemCatalogo) -> None:
    linha = s.get(ProcedureCatalogoBanco, item.nome) or ProcedureCatalogoBanco(nome=item.nome)
    linha.habilitada = item.habilitada
    linha.tipo = item.tipo
    linha.descricao = item.descricao
    linha.parametros = list(item.parametros)
    linha.colunas = list(item.colunas)
    linha.alterado_por = item.alterado_por
    linha.alterado_em = _para_banco(item.alterado_em)
    linha.lido_em = _para_banco(item.lido_em)
    s.add(linha)


class RepositorioCatalogoSql(RepositorioCatalogoMemoria):
    def __init__(self, sessoes: sessionmaker[Session]) -> None:
        super().__init__()
        self._sessoes = sessoes

    def obter(self, nome: str) -> ItemCatalogo | None:
        with self._sessoes() as s:
            x = s.get(ProcedureCatalogoBanco, nome)
            return _item(x) if x else None

    def listar(self) -> list[ItemCatalogo]:
        with self._sessoes() as s:
            return [
                _item(x)
                for x in s.scalars(
                    select(ProcedureCatalogoBanco).order_by(ProcedureCatalogoBanco.nome)
                )
            ]

    def salvar(self, item: ItemCatalogo) -> ItemCatalogo:
        with self._sessoes.begin() as s:
            gravar_item(s, item)
        return item

    def salvar_varios(self, itens: Iterable[ItemCatalogo]) -> None:
        with self._sessoes.begin() as s:
            for item in itens:
                gravar_item(s, item)
