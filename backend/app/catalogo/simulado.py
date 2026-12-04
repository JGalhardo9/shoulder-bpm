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
    tipo: str  # "lista", "consulta", "acao" ou "responsavel"
    descricao: str
    parametros: tuple[str, ...]
    executar: Callable[[Mapping[str, Any]], list[Linha]]
    colunas: tuple[str, ...] = ()  # o que a procedure devolve (consultas)


# lojas fictícias por marca (códigos 1xx Shoulder, 2xx Haight, 3xx Oriba)
_LOJAS_POR_MARCA = {
    "Shoulder": [
        "CENTRO",
        "SHOPPING PÁTIO",
        "AVENIDA",
        "SAVASSI",
        "BARRA",
        "MOEMA",
        "IGUATEMI",
        "PARK SHOPPING",
        "BOA VIAGEM",
        "MORUMBI",
        "LEBLON",
        "BATEL",
    ],
    "Haight": [
        "DIAS FERREIRA",
        "OSCAR FREIRE",
        "IPANEMA",
        "JARDINS",
        "PINHEIROS",
        "LOURDES",
        "MOINHOS",
        "ASA SUL",
    ],
    "Oriba": ["GARCIA", "VILA MADALENA", "BOTAFOGO", "FUNCIONÁRIOS", "PITUBA", "ALDEOTA"],
}
_PREFIXO_MARCA = {"Shoulder": 100, "Haight": 200, "Oriba": 300}
_FILIAIS = [
    {"id": str(_PREFIXO_MARCA[marca] + i), "rotulo": f"{marca.upper()} {nome}", "marca": marca}
    for marca, nomes in _LOJAS_POR_MARCA.items()
    for i, nome in enumerate(nomes, start=1)
] + [{"id": "900", "rotulo": "MATRIZ - ESCRITÓRIO", "marca": ""}]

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

# vendedoras por filial: (filial, código, nome) — fictícias
_VENDEDORAS = [
    ("101", "E101", "PAULO HENRIQUE DIAS"),
    ("101", "E102", "LETICIA ROCHA MOURA"),
    ("101", "E103", "SABRINA COSTA LEAL"),
    ("102", "E201", "TIAGO NUNES FARIA"),
    ("102", "E202", "BEATRIZ GOMES PINTO"),
    ("103", "E301", "CAMILA DUARTE SILVA"),
    ("103", "E302", "VITORIA ARAUJO MELO"),
]

# tickets por filial: (filial, registro, data, ticket, valor, vendedora atual)
_TICKETS = [
    ("101", "0025847", "20/11/2026", "20142776", 877.60, "E101"),
    ("101", "0025851", "21/11/2026", "20142810", 349.90, "E102"),
    ("101", "0025903", "24/11/2026", "20143022", 1259.00, "E103"),
    ("102", "0031177", "22/11/2026", "30155410", 499.00, "E201"),
    ("102", "0031190", "25/11/2026", "30155498", 729.80, "E202"),
    ("103", "0040021", "23/11/2026", "40110233", 189.90, "E301"),
]


def _brl(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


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


def _lojas(_p: Mapping[str, Any]) -> list[Linha]:
    return [f for f in _FILIAIS if f["id"] != "900"]


def _lojas_por_marca(p: Mapping[str, Any]) -> list[Linha]:
    marca = p.get("@marca")
    return [f for f in _lojas(p) if not marca or f["marca"] == marca]


def _tickets(p: Mapping[str, Any]) -> list[Linha]:
    filial = str(p.get("@filial") or "")
    return [
        {
            "id": reg,
            "rotulo": f"Registro:{reg} / Data:{data} / Ticket:{ticket} / Valor:{_brl(valor)}",
            "ticket": ticket,
            "valor": _brl(valor),
            "vendedora_atual": vend,
        }
        for (fil, reg, data, ticket, valor, vend) in _TICKETS
        if fil == filial
    ]


def _vendedoras(p: Mapping[str, Any]) -> list[Linha]:
    filial = str(p.get("@filial") or "")
    return [
        {"id": cod, "rotulo": f"{cod} - {nome}"}
        for (fil, cod, nome) in _VENDEDORAS
        if fil == filial
    ]


def _vendedoras_rede(_p: Mapping[str, Any]) -> list[Linha]:
    return [{"id": cod, "rotulo": f"{cod} - {nome}"} for (_fil, cod, nome) in _VENDEDORAS]


def _gerencia_comercial(_p: Mapping[str, Any]) -> list[Linha]:
    return [{"login": "bruno.costa"}]


class ErroDaProcedure(Exception):
    """Erro de negócio lançado pela procedure (RAISERROR/THROW): vai para a fila de atenção."""


def _altera_vendedor(p: Mapping[str, Any]) -> list[Linha]:
    # falha simulada, para a demonstração do suporte: a vendedora nova já é a do ticket
    atual = next((v for (_f, reg, *_r, v) in _TICKETS if reg == str(p.get("@registro"))), None)
    if atual and atual == p.get("@nova_vendedora"):
        raise ErroDaProcedure(
            f"Msg 50000: a vendedora {atual} já é a vendedora do registro {p.get('@registro')}."
        )
    return [{"resultado": "Vendedora alterada no LINX e na loja (simulado)"}]


def _valida_funcionario(p: Mapping[str, Any]) -> list[Linha]:
    """Procura pelo CPF (com ou sem pontuação) entre os funcionários fictícios."""
    cpf = "".join(ch for ch in str(p.get("@cpf") or "") if ch.isdigit())
    for filial, chapa, nome, cpf_f, cargo, email in _FUNCIONARIOS:
        if cpf and cpf == "".join(ch for ch in cpf_f if ch.isdigit()):
            return [
                {
                    "nome": nome,
                    "tipo": "matriz" if filial == "900" else "loja",
                    "cargo": cargo,
                    "matricula": chapa,
                    "email": email,
                }
            ]
    return []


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
        ProcedureSimulada(
            "TIC01_VALIDA_CPF",
            "consulta",
            "Valida o CPF/CNPJ e devolve os dados do funcionário",
            ("@cpf",),
            _valida_funcionario,
            ("nome", "tipo", "cargo", "matricula", "email"),
        ),
        ProcedureSimulada("CML01_LISTA_FILIAIS", "lista", "Lojas", (), _lojas),
        ProcedureSimulada(
            "GER_LISTA_LOJAS",
            "lista",
            "Lojas ativas com a marca (Shoulder, Haight, Oriba)",
            ("@marca",),
            _lojas_por_marca,
        ),
        ProcedureSimulada(
            "CML01_LISTA_TICKETS", "lista", "Tickets da filial no período", ("@filial",), _tickets
        ),
        ProcedureSimulada(
            "CML01_LISTA_VENDEDORAS", "lista", "Vendedoras da filial", ("@filial",), _vendedoras
        ),
        ProcedureSimulada(
            "CML01_LISTA_VENDEDORAS_REDE",
            "lista",
            "Vendedoras de todas as lojas",
            (),
            _vendedoras_rede,
        ),
        ProcedureSimulada(
            "CML01_GERENCIA_COMERCIAL",
            "responsavel",
            "Login da Gerência Comercial responsável pela filial",
            ("@filial",),
            _gerencia_comercial,
        ),
        ProcedureSimulada(
            "CML01_ALTERAR_VENDEDOR_VENDA_NEW",
            "acao",
            "Altera a vendedora do ticket ou pedido no LINX e na loja",
            (
                "@protocolo",
                "@tipo_alteracao",
                "@filial",
                "@registro",
                "@nova_vendedora",
                "@nova_vendedora_entre_lojas",
                "@itens",
                "@pedidos",
                "@chave_execucao",
            ),
            _altera_vendedor,
        ),
    ]
}


class CatalogoSimulado:
    def procedures(self) -> list[ProcedureSimulada]:
        return sorted(PROCEDURES.values(), key=lambda p: p.nome)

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

    def consultar(self, nome: str, parametros: Mapping[str, Any]) -> Linha | None:
        """Consulta (botão do formulário): a primeira linha devolvida, ou nada."""
        proc = PROCEDURES.get(nome)
        if proc is None or proc.tipo != "consulta":
            raise ProcedureNaoLiberada(nome)
        linhas = self.executar(nome, parametros)
        return linhas[0] if linhas else None
