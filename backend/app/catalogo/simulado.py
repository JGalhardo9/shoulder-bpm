"""Catálogo SIMULADO (protótipo): procedures, views, tabelas e funções.

Nenhuma chamada sai da máquina e nenhum banco é tocado. Os nomes imitam o padrão
real (prefixo do processo em dbo), mas os dados são fictícios.

No MVP, esta classe é trocada por um executor que só faz `EXEC` das procedures
habilitadas no catálogo e `SELECT` nas views, tabelas e funções liberadas, sempre com
parâmetros e nomes conferidos — nunca ALTER, nunca escrita em dbo (ver CLAUDE.md).
"""

from collections.abc import Callable, Mapping, Sequence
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
    colunas: tuple[str, ...] = ()  # o que devolve
    objeto: str = "proc"  # "proc", "view", "tabela" ou "funcao"


# usos que o formulário pode ler (as ações gravam e ficam na Automação do fluxo)
TIPOS_DO_FORMULARIO = ("lista", "consulta")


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


def _lojas_ativas(p: Mapping[str, Any]) -> list[Linha]:
    return [{"codigo": f["id"], "loja": f["rotulo"], "marca": f["marca"]} for f in _lojas(p)]


def _funcionarios_view(_p: Mapping[str, Any]) -> list[Linha]:
    return [
        {"filial": fil, "chapa": chapa, "nome": nome, "cargo": cargo}
        for (fil, chapa, nome, _cpf, cargo, _email) in _FUNCIONARIOS
    ] + [
        {"filial": fil, "chapa": cod, "nome": nome, "cargo": "VENDEDORA"}
        for (fil, cod, nome) in _VENDEDORAS
        if nome not in {f[2] for f in _FUNCIONARIOS}
    ]


def _cargos(_p: Mapping[str, Any]) -> list[Linha]:
    return [{"cargo": c} for c in sorted({f[4] for f in _FUNCIONARIOS})]


_MOTIVOS = [
    "Venda registrada na vendedora errada",
    "Venda dividida entre vendedoras",
    "Vendedora transferida de loja",
    "Outro",
]
_DEPARTAMENTOS = ["Comercial", "Financeiro", "Logística", "RH", "TI"]


def _motivos(_p: Mapping[str, Any]) -> list[Linha]:
    return [{"codigo": i, "motivo": m} for i, m in enumerate(_MOTIVOS, start=1)]


def _departamentos(_p: Mapping[str, Any]) -> list[Linha]:
    return [{"codigo": i, "departamento": d} for i, d in enumerate(_DEPARTAMENTOS, start=1)]


def _dados_ticket(p: Mapping[str, Any]) -> list[Linha]:
    return [
        {"ticket": ticket, "valor": _brl(valor), "vendedora_atual": vend}
        for (_f, reg, _d, ticket, valor, vend) in _TICKETS
        if reg == str(p.get("@registro") or "")
    ]


def _total_vendas(p: Mapping[str, Any]) -> list[Linha]:
    vendedora = str(p.get("@vendedora") or "")
    valores = [valor for (*_x, valor, vend) in _TICKETS if vend == vendedora]
    return [{"total": round(sum(valores), 2), "tickets": len(valores)}]


def _libera_acessos(p: Mapping[str, Any]) -> list[Linha]:
    return [{"resultado": "Acessos liberados (simulado)", "chave": p.get("@chave_execucao")}]


# RHU.01 (desligamento): lojas que cada pessoa atende — fictício; quem não está aqui vê todas
_LOJAS_DO_USUARIO = {"ana.ribeiro": ("101", "102"), "eva.martins": ("101", "102", "103")}

# (filial, chapa, nome, cargo, sindicato, início do trintídio, data-base, dias de aviso)
_ATIVOS_RHU = [
    ("101", "200101", "MARINA ALVES TEIXEIRA", "GERENTE LOJA", "", "", "", ""),
    ("101", "200102", "PAULO HENRIQUE DIAS", "VENDEDOR", "", "", "", ""),
    ("101", "200103", "LETICIA ROCHA MOURA", "CAIXA", "", "", "", ""),
    ("101", "200104", "SABRINA COSTA LEAL", "GERENTE ASSISTENTE", "", "", "", ""),
    ("102", "200201", "RENATA BORGES LIMA", "GERENTE DE LOJA", "", "", "", ""),
    (
        "102",
        "200202",
        "TIAGO NUNES FARIA",
        "VENDEDOR",
        "SINDICATO DOS COMERCIÁRIOS (FICTÍCIO)",
        "2027-01-02",
        "2027-02-01",
        "36",
    ),
    ("102", "200203", "BEATRIZ GOMES PINTO", "VENDEDORA", "", "", "", ""),
    ("103", "200301", "CAMILA DUARTE SILVA", "SUBGERENTE", "", "", "", ""),
    ("103", "200302", "VITORIA ARAUJO MELO", "VENDEDORA", "", "", "", ""),
]


def _filiais_do_usuario(p: Mapping[str, Any]) -> list[Linha]:
    minhas = _LOJAS_DO_USUARIO.get(str(p.get("@usuario") or ""))
    return [f for f in _lojas(p) if minhas is None or f["id"] in minhas]


def _ativos_rhu(p: Mapping[str, Any]) -> list[Linha]:
    filial = str(p.get("@filial") or "")
    return [
        {
            "id": chapa,
            "rotulo": nome,
            "chapa": chapa,
            "cargo": cargo,
            "sindicato": sind,
            "data_trintidio": trint,
            "data_base": base,
            "dias_aviso": dias,
        }
        for (fil, chapa, nome, cargo, sind, trint, base, dias) in _ATIVOS_RHU
        if fil == filial
    ]


def _aviso_por_email(p: Mapping[str, Any]) -> list[Linha]:
    return [{"resultado": "E-mail enviado (simulado)", "chave": p.get("@chave_execucao")}]


_PARAMS_AVISO_RHU = ("@protocolo", "@filial", "@colaborador", "@chave_execucao")

PROCEDURES: dict[str, ProcedureSimulada] = {
    p.nome: p
    for p in [
        ProcedureSimulada(
            "TIC01_LISTA_FILIAIS",
            "lista",
            "Filiais ativas",
            ("@tipo_funcionario",),
            _filiais,
            ("id", "rotulo", "marca"),
        ),
        ProcedureSimulada(
            "TIC01_LISTA_FUNCIONARIOS",
            "lista",
            "Funcionários da filial, com CPF, chapa, cargo e e-mail",
            ("@filial",),
            _funcionarios,
            ("id", "rotulo", "cpf", "chapa", "cargo", "email"),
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
        ProcedureSimulada(
            "CML01_LISTA_FILIAIS", "lista", "Lojas", (), _lojas, ("id", "rotulo", "marca")
        ),
        ProcedureSimulada(
            "GER_LISTA_LOJAS",
            "lista",
            "Lojas ativas com a marca (Shoulder, Haight, Oriba)",
            ("@marca",),
            _lojas_por_marca,
            ("id", "rotulo", "marca"),
        ),
        ProcedureSimulada(
            "CML01_LISTA_TICKETS",
            "lista",
            "Tickets da filial no período",
            ("@filial",),
            _tickets,
            ("id", "rotulo", "ticket", "valor", "vendedora_atual"),
        ),
        ProcedureSimulada(
            "CML01_LISTA_VENDEDORAS",
            "lista",
            "Vendedoras da filial",
            ("@filial",),
            _vendedoras,
            ("id", "rotulo"),
        ),
        ProcedureSimulada(
            "CML01_LISTA_VENDEDORAS_REDE",
            "lista",
            "Vendedoras de todas as lojas",
            (),
            _vendedoras_rede,
            ("id", "rotulo"),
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
        ProcedureSimulada(
            "RHU01_LISTA_FILIAIS_USUARIO",
            "lista",
            "Lojas que a pessoa atende (quem abre o desligamento)",
            ("@usuario",),
            _filiais_do_usuario,
            ("id", "rotulo", "marca"),
        ),
        ProcedureSimulada(
            "RHU01_LISTA_FUNCIONARIOS_ATIVOS",
            "lista",
            "Funcionários ativos da loja, com cargo, chapa e dados do sindicato",
            ("@filial",),
            _ativos_rhu,
            (
                "id",
                "rotulo",
                "chapa",
                "cargo",
                "sindicato",
                "data_trintidio",
                "data_base",
                "dias_aviso",
            ),
        ),
        ProcedureSimulada(
            "RHU01_AVISA_SUPERVISAO",
            "acao",
            "Avisa por e-mail a supervisão comercial da loja",
            _PARAMS_AVISO_RHU,
            _aviso_por_email,
        ),
        ProcedureSimulada(
            "RHU01_AVISA_DIRETORIA",
            "acao",
            "Avisa por e-mail a diretoria, a gerência comercial e o RH",
            _PARAMS_AVISO_RHU,
            _aviso_por_email,
        ),
        ProcedureSimulada(
            "RHU01_AVISA_FINALIZACAO",
            "acao",
            "Avisa por e-mail que o desligamento foi finalizado",
            _PARAMS_AVISO_RHU,
            _aviso_por_email,
        ),
        ProcedureSimulada(
            "VW_LOJAS_ATIVAS",
            "lista",
            "Lojas ativas, com o código e a marca",
            (),
            _lojas_ativas,
            ("codigo", "loja", "marca"),
            "view",
        ),
        ProcedureSimulada(
            "VW_FUNCIONARIOS",
            "lista",
            "Funcionários de todas as filiais, com a filial e o cargo",
            (),
            _funcionarios_view,
            ("filial", "chapa", "nome", "cargo"),
            "view",
        ),
        ProcedureSimulada(
            "VW_CARGOS", "lista", "Cargos dos funcionários", (), _cargos, ("cargo",), "view"
        ),
        ProcedureSimulada(
            "TB_MOTIVOS_ALTERACAO",
            "lista",
            "Motivos de alteração de vendedora",
            (),
            _motivos,
            ("codigo", "motivo"),
            "tabela",
        ),
        ProcedureSimulada(
            "TB_DEPARTAMENTOS",
            "lista",
            "Departamentos da matriz",
            (),
            _departamentos,
            ("codigo", "departamento"),
            "tabela",
        ),
        ProcedureSimulada(
            "FN_DADOS_TICKET",
            "lista",
            "Ticket, valor e vendedora atual de um registro",
            ("@registro",),
            _dados_ticket,
            ("ticket", "valor", "vendedora_atual"),
            "funcao",
        ),
        ProcedureSimulada(
            "FN_TOTAL_VENDAS_VENDEDORA",
            "lista",
            "Total vendido e quantidade de tickets da vendedora",
            ("@vendedora",),
            _total_vendas,
            ("total", "tickets"),
            "funcao",
        ),
    ]
}


def _passa(valor: Any, op: str, esperado: Any) -> bool:
    a, b = str(valor if valor is not None else "").casefold(), str(esperado).casefold()
    if op == "contem":
        return b in a
    return (a == b) == (op == "=")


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

    def ler(
        self,
        nome: str,
        objeto: str,
        parametros: Mapping[str, Any],
        filtros: Sequence[tuple[str, str, Any]] = (),
    ) -> list[Linha]:
        """Leitura do formulário (objeto de banco de dados): procedure, view, tabela ou função.

        Só objetos de uso do formulário (lista ou consulta) e do tipo pedido; view e tabela
        não recebem parâmetros, mas podem ser filtradas: (coluna, "=" | "!=" | "contem", valor),
        todos juntos (E). No MVP: `SELECT ... WHERE coluna = ?` com a coluna conferida.
        """
        proc = PROCEDURES.get(nome)
        if proc is None or proc.tipo not in TIPOS_DO_FORMULARIO or proc.objeto != objeto:
            raise ProcedureNaoLiberada(nome)
        if objeto not in ("view", "tabela"):
            return self.executar(nome, parametros)
        for coluna, _op, _v in filtros:
            if coluna not in proc.colunas:
                raise ProcedureNaoLiberada(f"{nome}: coluna desconhecida {coluna}")
        return [
            linha
            for linha in self.executar(nome, {})
            if all(_passa(linha.get(c), op, v) for c, op, v in filtros)
        ]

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
