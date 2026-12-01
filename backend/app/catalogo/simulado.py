"""Catálogo de procedures SIMULADO (protótipo).

Nenhuma chamada sai da máquina e nenhum banco é tocado. Os nomes imitam o padrão
real (prefixo do processo em dbo), mas os dados são fictícios.

No MVP, esta classe é trocada por um executor que só faz `EXEC` das procedures
habilitadas no catálogo — nunca ALTER, nunca escrita em dbo (ver CLAUDE.md).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

Linha = dict[str, Any]


class ProcedureNaoLiberada(Exception):
    pass


@dataclass(frozen=True)
class ProcedureSimulada:
    nome: str
    tipo: str  # "lista", "acao" ou "responsavel"
    descricao: str
    parametros: tuple[str, ...]
    executar: Callable[[Mapping[str, Any]], list[Linha]]


_FILIAIS = [
    {"id": "101", "rotulo": "LOJA CENTRO"},
    {"id": "102", "rotulo": "LOJA SHOPPING PÁTIO"},
    {"id": "103", "rotulo": "LOJA AVENIDA"},
    {"id": "900", "rotulo": "MATRIZ - ESCRITÓRIO"},
]

# (filial, chapa, nome, cpf, cargo, e-mail) — pessoas fictícias
_FUNCIONARIOS = [
    ("101", "200101", "MARINA ALVES TEIXEIRA", "000.000.001-91", "GERENTE LOJA", ""),
    ("101", "200102", "PAULO HENRIQUE DIAS", "000.000.002-72", "VENDEDOR", ""),
    ("101", "200103", "LETICIA ROCHA MOURA", "000.000.003-53", "CAIXA", ""),
    ("102", "200201", "RENATA BORGES LIMA", "000.000.004-34", "GERENTE LOJA", ""),
    ("102", "200202", "TIAGO NUNES FARIA", "000.000.005-15", "VENDEDOR", ""),
    ("103", "200301", "CAMILA DUARTE SILVA", "000.000.006-04", "SUBGERENTE", ""),
    (
        "900",
        "100901",
        "FELIPE MARTINS CRUZ",
        "000.000.007-87",
        "ANALISTA FINANCEIRO",
        "felipe.cruz@exemplo.com.br",
    ),
    (
        "900",
        "100902",
        "JULIA PRADO REIS",
        "000.000.008-68",
        "COORDENADORA RH",
        "julia.reis@exemplo.com.br",
    ),
]

_SUPERVISORES = {"101": "bruno.costa", "102": "bruno.costa", "103": "bruno.costa"}


def _filiais(p: Mapping[str, Any]) -> list[Linha]:
    tipo = p.get("@tipo_funcionario")
    if tipo == "matriz":
        return [f for f in _FILIAIS if f["id"] == "900"]
    if tipo == "loja":
        return [f for f in _FILIAIS if f["id"] != "900"]
    return list(_FILIAIS)


def _funcionarios(p: Mapping[str, Any]) -> list[Linha]:
    filial = str(p.get("@filial") or "")
    return [
        {"id": chapa, "rotulo": nome, "cpf": cpf, "chapa": chapa, "cargo": cargo, "email": email}
        for (fil, chapa, nome, cpf, cargo, email) in _FUNCIONARIOS
        if fil == filial
    ]


def _supervisor(p: Mapping[str, Any]) -> list[Linha]:
    login = _SUPERVISORES.get(str(p.get("@filial") or ""), "carla.souza")
    return [{"login": login}]


def _libera_acessos(p: Mapping[str, Any]) -> list[Linha]:
    return [{"resultado": "Acessos liberados (simulado)", "chave": p.get("@chave_execucao")}]


PROCEDURES: dict[str, ProcedureSimulada] = {
    p.nome: p
    for p in [
        ProcedureSimulada(
            "TIC01_LISTA_FILIAIS", "lista", "Filiais ativas", ("@tipo_funcionario",), _filiais
        ),
        ProcedureSimulada(
            "TIC01_LISTA_FUNCIONARIOS",
            "lista",
            "Funcionários da filial, com CPF, chapa, cargo e e-mail",
            ("@filial",),
            _funcionarios,
        ),
        ProcedureSimulada(
            "TIC01_SUPERVISOR_DA_FILIAL",
            "responsavel",
            "Login do supervisor responsável pela filial",
            ("@filial",),
            _supervisor,
        ),
        ProcedureSimulada(
            "TIC01_LIBERA_ACESSOS",
            "acao",
            "Libera desconto, LINX, e-mail, BPM e Wi-Fi",
            (
                "@protocolo",
                "@chapa",
                "@desconto",
                "@linx",
                "@apelido_linx",
                "@email_gerencial",
                "@bpm",
                "@wifi",
                "@mac_address",
                "@chave_execucao",
            ),
            _libera_acessos,
        ),
    ]
}


class CatalogoSimulado:
    def executar(self, nome: str, parametros: Mapping[str, Any]) -> list[Linha]:
        proc = PROCEDURES.get(nome)
        if proc is None:
            raise ProcedureNaoLiberada(nome)
        desconhecidos = set(parametros) - set(proc.parametros)
        if desconhecidos:
            raise ProcedureNaoLiberada(f"{nome}: parâmetros desconhecidos {sorted(desconhecidos)}")
        return proc.executar(parametros)

    def listar(self, nome: str, parametros: Mapping[str, Any]) -> list[Linha]:
        proc = PROCEDURES.get(nome)
        if proc is None or proc.tipo != "lista":
            raise ProcedureNaoLiberada(nome)
        return self.executar(nome, parametros)
