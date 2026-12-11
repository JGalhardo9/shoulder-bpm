"""Fontes de dados: o que a TI liberou do banco da empresa para o BPM usar.

O banco tem as procedures, views, tabelas e funções (no MVP, lidas de `sys.procedures`,
`sys.parameters` e afins, só leitura). O catálogo guarda, no schema `bpm_lite`, o que o BPM
decidiu sobre cada uma: se está habilitada, para que serve (lista, consulta, ação ou
responsável), a descrição e os parâmetros e colunas da última leitura. Só o que está
habilitado pode ser usado no construtor e executado pelo motor.

Objeto sem registro no catálogo segue o padrão do protótipo (os objetos de exemplo já vêm
habilitados; as cópias de backup e teste, não).
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

USOS = ("lista", "consulta", "acao", "responsavel")

# para que cada tipo de objeto pode servir (view e tabela só são lidas; função não grava)
USOS_DO_OBJETO: dict[str, tuple[str, ...]] = {
    "proc": USOS,
    "funcao": ("lista", "consulta"),
    "view": ("lista",),
    "tabela": ("lista",),
}

# cópias de backup e teste: _BKP, _BKP_<data>, _TESTE, _dev, ou terminadas numa data
_COPIA = re.compile(r"(_BKP(_\d{6,8})?|_TESTE?|_DEV|_OLD|_\d{6,8})$", re.IGNORECASE)
_PREFIXO = re.compile(r"^([A-Z]{3}[0-9O]{2})_")


def agora() -> datetime:
    return datetime.now(UTC)


def eh_copia(nome: str) -> bool:
    return bool(_COPIA.search(nome))


def prefixo(nome: str) -> str | None:
    """O código do processo no começo do nome (`CML01_` → `CML01`), se houver."""
    m = _PREFIXO.match(nome.upper())
    return m.group(1) if m else None


def _normal(p: str) -> str:
    return p[:3] + p[3:].replace("O", "0")


def prefixos_parecidos(nomes: Iterable[str]) -> list[tuple[str, str]]:
    """Prefixos diferentes que só mudam pela letra O no lugar do zero (`CMLO5` e `CML05`)."""
    por_normal: dict[str, set[str]] = {}
    for nome in nomes:
        p = prefixo(nome)
        if p:
            por_normal.setdefault(_normal(p), set()).add(p)
    pares = []
    for grupo in por_normal.values():
        if len(grupo) > 1:
            ordenados = sorted(grupo, key=lambda x: ("O" in x[3:], x))
            pares += [(ordenados[0], outro) for outro in ordenados[1:]]
    return sorted(pares)


@dataclass(frozen=True)
class ItemCatalogo:
    nome: str
    habilitada: bool
    tipo: str  # uso: lista, consulta, acao ou responsavel
    descricao: str
    parametros: tuple[str, ...] = ()  # como estavam na última leitura do banco
    colunas: tuple[str, ...] = ()
    alterado_por: str | None = None
    alterado_em: datetime | None = None
    lido_em: datetime | None = None


class RegraCatalogoViolada(Exception):
    """Operação recusada (mensagem pronta para a tela)."""


class RepositorioCatalogoMemoria:
    """O que o BPM decidiu sobre cada objeto do banco (no MVP, `bpm_lite.ProcedureCatalogo`)."""

    _PERSISTIR = ("_itens",)  # o que vai para o arquivo do protótipo

    def __init__(self) -> None:
        self._itens: dict[str, ItemCatalogo] = {}

    def obter(self, nome: str) -> ItemCatalogo | None:
        return self._itens.get(nome)

    def listar(self) -> list[ItemCatalogo]:
        return sorted(self._itens.values(), key=lambda i: i.nome)

    def salvar(self, item: ItemCatalogo) -> ItemCatalogo:
        self._itens[item.nome] = item
        return item

    def salvar_varios(self, itens: Iterable[ItemCatalogo]) -> None:
        for item in itens:
            self._itens[item.nome] = item
