"""Catálogo SIMULADO (protótipo): procedures, views, tabelas e funções.

Nenhuma chamada sai da máquina e nenhum banco é tocado. Os nomes imitam o padrão
real (prefixo do processo em dbo), mas os dados são fictícios.

No MVP, esta classe é trocada por um executor que só faz `EXEC` das procedures
habilitadas no catálogo e `SELECT` nas views, tabelas e funções liberadas, sempre com
parâmetros e nomes conferidos — nunca ALTER, nunca escrita em dbo (ver CLAUDE.md).
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from app.catalogo.fontes import ItemCatalogo, RepositorioCatalogoMemoria, eh_copia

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


# CML.04 (vale-troca e bonificação): clientes, vendas, parcelas e itens — tudo fictício
# (código, nome, CPF, celular, e-mail)
_CLIENTES = [
    ("C001", "ADRIANA FONSECA MELO", "000.000.011-01", "(11) 90000-0001", "adriana@exemplo.com.br"),
    (
        "C002",
        "BEATRIZ CAMPOS VIEIRA",
        "000.000.012-82",
        "(11) 90000-0002",
        "beatriz@exemplo.com.br",
    ),
    ("C003", "CLARA MENDES ROCHA", "000.000.013-63", "(21) 90000-0003", "clara@exemplo.com.br"),
    ("C004", "DANIELA PIRES COSTA", "000.000.014-44", "(31) 90000-0004", "daniela@exemplo.com.br"),
]
# (filial, venda, data, ticket ou pedido, NF, série, cliente)
_VENDAS_CML04 = [
    ("101", "V101-0001", "18/11/2026", "20142701", "000045871", "1", "C001"),
    ("101", "V101-0002", "26/11/2026", "20143150", "000045990", "1", "C002"),
    ("102", "V102-0001", "21/11/2026", "30155377", "000031204", "2", "C003"),
    ("103", "V103-0001", "24/11/2026", "40110298", "000012877", "1", "C004"),
]
# venda -> parcelas: (forma de pagamento, valor)
_PARCELAS_CML04 = {
    "V101-0001": [("CARTÃO DE CRÉDITO 1/2", 459.95), ("CARTÃO DE CRÉDITO 2/2", 459.95)],
    "V101-0002": [("PIX", 389.90)],
    "V102-0001": [("CARTÃO DE DÉBITO", 699.80)],
    "V103-0001": [("VALE-TROCA", 120.00), ("CARTÃO DE CRÉDITO 1/1", 239.90)],
}
# venda -> itens: (produto, grade, cor, quantidade, desconto, frete, valor)
_ITENS_CML04 = {
    "V101-0001": [
        ("VESTIDO MIDI LINHO", "M", "AREIA", 1, 0.00, 0.00, 599.90),
        ("BLUSA SEDA MANGA LONGA", "P", "OFF WHITE", 1, 30.00, 0.00, 320.00),
    ],
    "V101-0002": [("CALÇA ALFAIATARIA", "40", "PRETO", 1, 0.00, 0.00, 389.90)],
    "V102-0001": [
        ("SAIA PLISSADA", "38", "VERDE", 1, 0.00, 19.90, 349.90),
        ("CAMISA TRICOLINE", "P", "BRANCO", 1, 0.00, 0.00, 330.00),
    ],
    "V103-0001": [("JAQUETA JEANS", "M", "AZUL", 1, 0.00, 0.00, 359.90)],
}
_PERCENTUAIS_BONUS = ("10", "15", "20", "30", "50", "100")
# (código, motivo, tipo)
_MOTIVOS_CML04 = [
    ("1", "Produto com defeito", "troca"),
    ("2", "Troca fora do prazo", "troca"),
    ("3", "Atraso na entrega", "troca"),
    ("4", "Atendimento abaixo do esperado", "bonificacao"),
    ("5", "Cliente fidelidade", "bonificacao"),
    ("6", "Outro", "troca"),
    ("7", "Outro", "bonificacao"),
]


def _numero(valor: Any) -> float:
    try:
        return float(str(valor).replace(",", "."))
    except ValueError:
        return 0.0


def _clientes_cml04(_p: Mapping[str, Any]) -> list[Linha]:
    return [
        {"id": cod, "rotulo": f"{nome} - {cpf}", "nome": nome, "cpf": cpf, "celular": cel}
        for (cod, nome, cpf, cel, _email) in _CLIENTES
    ]


def _vendas_cml04(p: Mapping[str, Any]) -> list[Linha]:
    filial = str(p.get("@filial") or "")
    clientes = {c[0]: c for c in _CLIENTES}
    linhas = []
    for fil, venda, data, ticket, nf, serie, cli in _VENDAS_CML04:
        if fil != filial:
            continue
        _cod, nome, cpf, _cel, email = clientes[cli]
        total = sum(v for (*_x, v) in _ITENS_CML04[venda])
        linhas.append(
            {
                "id": venda,
                "rotulo": f"Ticket/Pedido {ticket} - {data} - {nome} - {_brl(total)}",
                "nome_cliente": nome,
                "cpf_cliente": cpf,
                "email": email,
                "nf_troca": nf,
                "serie_nf": serie,
            }
        )
    return linhas


def _parcelas_cml04(p: Mapping[str, Any]) -> list[Linha]:
    """Uma linha só, com as parcelas numa coluna (no banco: FOR JSON), para a tabela de itens."""
    venda = str(p.get("@venda") or "")
    if venda not in _PARCELAS_CML04:
        return []
    ticket = next(v[3] for v in _VENDAS_CML04 if v[1] == venda)
    parcelas = [
        {"parcela": str(n), "ticket": ticket, "pagamento": forma, "valor": _brl(valor)}
        for n, (forma, valor) in enumerate(_PARCELAS_CML04[venda], start=1)
    ]
    return [{"parcelas": parcelas, "quantidade": len(parcelas)}]


def _itens_cml04(p: Mapping[str, Any]) -> list[Linha]:
    """Itens da venda (numa coluna, para a tabela) e as somas: valor da troca e frete."""
    venda = str(p.get("@venda") or "")
    if venda not in _ITENS_CML04:
        return []
    ticket = next(v[3] for v in _VENDAS_CML04 if v[1] == venda)
    itens = _ITENS_CML04[venda]
    return [
        {
            "itens": [
                {
                    "item": str(n),
                    "produto": prod,
                    "ticket": ticket,
                    "grade": grade,
                    "cor": cor,
                    "quantidade": str(qtd),
                    "desconto": _brl(desc),
                    "frete": _brl(frete),
                    "valor": _brl(valor),
                }
                for n, (prod, grade, cor, qtd, desc, frete, valor) in enumerate(itens, start=1)
            ],
            "valor_troca": round(sum(i[6] for i in itens), 2),
            "soma_frete": round(sum(i[5] for i in itens), 2),
        }
    ]


def _percentuais_cml04(_p: Mapping[str, Any]) -> list[Linha]:
    return [{"id": pct, "rotulo": f"{pct}%"} for pct in _PERCENTUAIS_BONUS]


def _motivos_cml04(p: Mapping[str, Any]) -> list[Linha]:
    tipo = str(p.get("@tipo") or "")
    return [{"id": cod, "rotulo": m, "tipo": t} for (cod, m, t) in _MOTIVOS_CML04 if t == tipo]


def _calcula_vale_cml04(p: Mapping[str, Any]) -> list[Linha]:
    """Cálculo fictício (a regra real fica na procedure do banco): bônus = % do valor da troca;
    o frete entra no total só se a loja marcar; o cupom é o total mais o bônus."""
    troca = _numero(p.get("@valor_troca"))
    bonus = round(troca * _numero(p.get("@percentual")) / 100, 2)
    frete = _numero(p.get("@soma_frete")) if p.get("@adiciona_frete") == "S" else 0.0
    total = round(troca + frete, 2)
    return [
        {
            "bonus": bonus,
            "saldo_bonus": round(bonus + _numero(p.get("@saldo_vale_troca")), 2),
            "total_troca": total,
            "valor_cupom": round(total + bonus, 2),
        }
    ]


def _gera_vale_cml04(p: Mapping[str, Any]) -> list[Linha]:
    """Gera o vale (no antigo, um web service de gift card); devolve o código do vale."""
    bonificacao = p.get("@tipo") == "bonificacao"
    valor = _numero(p.get("@valor_bonificacao" if bonificacao else "@valor_bonus"))
    codigo = "VT" + "".join(ch for ch in str(p.get("@protocolo") or "") if ch.isdigit())
    return [
        {
            "resultado": f"Vale {codigo} gerado de {_brl(valor)} (simulado)",
            "codigo_vale": codigo,
            "mensagem": f"Vale de {_brl(valor)} gerado para o CPF do cliente.",
        }
    ]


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
            "CML04_LISTA_FILIAIS_USUARIO",
            "lista",
            "Lojas que a pessoa atende (a matriz vê todas)",
            ("@usuario",),
            _filiais_do_usuario,
            ("id", "rotulo", "marca"),
        ),
        ProcedureSimulada(
            "CML04_LISTA_CLIENTES",
            "lista",
            "Clientes do varejo ativos, com CPF e celular",
            (),
            _clientes_cml04,
            ("id", "rotulo", "nome", "cpf", "celular"),
        ),
        ProcedureSimulada(
            "CML04_LISTA_VENDAS",
            "lista",
            "Tickets e pedidos da loja, com o cliente e a nota fiscal",
            ("@filial",),
            _vendas_cml04,
            ("id", "rotulo", "nome_cliente", "cpf_cliente", "email", "nf_troca", "serie_nf"),
        ),
        ProcedureSimulada(
            "CML04_PARCELAS_VENDA",
            "consulta",
            "Parcelas (formas de pagamento) do ticket ou pedido",
            ("@venda",),
            _parcelas_cml04,
            ("parcelas", "quantidade"),
        ),
        ProcedureSimulada(
            "CML04_ITENS_VENDA",
            "consulta",
            "Itens do ticket ou pedido, com o valor da troca e a soma do frete",
            ("@venda",),
            _itens_cml04,
            ("itens", "valor_troca", "soma_frete"),
        ),
        ProcedureSimulada(
            "CML04_LISTA_PERCENTUAIS",
            "lista",
            "Percentuais de bônus do vale-troca",
            (),
            _percentuais_cml04,
            ("id", "rotulo"),
        ),
        ProcedureSimulada(
            "CML04_LISTA_MOTIVOS",
            "lista",
            "Motivos da solicitação, por tipo (troca ou bonificação)",
            ("@tipo",),
            _motivos_cml04,
            ("id", "rotulo", "tipo"),
        ),
        ProcedureSimulada(
            "CML04_CALCULA_VALE",
            "consulta",
            "Calcula o bônus, o total da troca e o valor do cupom (só calcula, não grava)",
            ("@percentual", "@valor_troca", "@soma_frete", "@adiciona_frete", "@saldo_vale_troca"),
            _calcula_vale_cml04,
            ("bonus", "saldo_bonus", "total_troca", "valor_cupom"),
        ),
        ProcedureSimulada(
            "CML04_GERA_VALE",
            "acao",
            "Gera o vale-troca ou o vale-bônus (gift card) e devolve o código",
            (
                "@protocolo",
                "@tipo",
                "@cpf_troca",
                "@cpf_bonificacao",
                "@valor_bonus",
                "@valor_bonificacao",
                "@chave_execucao",
            ),
            _gera_vale_cml04,
            ("resultado", "codigo_vale", "mensagem"),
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


def _nada(_p: Mapping[str, Any]) -> list[Linha]:
    return []


# Objetos que também existem no banco simulado, mas não vêm habilitados: cópias de backup e
# teste (ficam ocultas na tela) e um prefixo com a letra O no lugar do zero, como no banco real.
EXTRAS_DO_BANCO: dict[str, ProcedureSimulada] = {
    p.nome: p
    for p in [
        ProcedureSimulada(
            "CML01_ALTERAR_VENDEDOR_VENDA_NEW_BKP",
            "acao",
            "Cópia de backup da troca de vendedora",
            ("@protocolo", "@registro", "@vendedora_nova"),
            _nada,
        ),
        ProcedureSimulada(
            "TIC01_LIBERA_ACESSOS_TESTE",
            "acao",
            "Cópia de teste da liberação de acessos",
            ("@protocolo", "@cpf"),
            _nada,
        ),
        ProcedureSimulada(
            "TIC01_LISTA_FILIAIS_DEV",
            "lista",
            "Cópia de desenvolvimento da lista de filiais",
            ("@tipo_funcionario",),
            _nada,
            ("id", "rotulo"),
        ),
        ProcedureSimulada(
            "CML04_GERA_VALE_20261115",
            "acao",
            "Cópia antiga da geração do vale",
            ("@protocolo", "@valor"),
            _nada,
        ),
        ProcedureSimulada(
            "CML05_LISTA_PRODUTOS",
            "lista",
            "Produtos da coleção",
            ("@colecao",),
            _nada,
            ("id", "rotulo", "preco"),
        ),
        ProcedureSimulada(
            "CMLO5_LISTA_PRODUTOS_ESTOQUE",
            "lista",
            "Produtos com estoque (prefixo com a letra O)",
            ("@filial",),
            _nada,
            ("id", "rotulo", "estoque"),
        ),
    ]
}

# tudo o que o banco simulado tem (no MVP: lido de sys.procedures, sys.views, sys.tables...)
OBJETOS_DO_BANCO: dict[str, ProcedureSimulada] = {**PROCEDURES, **EXTRAS_DO_BANCO}


def _passa(valor: Any, op: str, esperado: Any) -> bool:
    a, b = str(valor if valor is not None else "").casefold(), str(esperado).casefold()
    if op == "contem":
        return b in a
    return (a == b) == (op == "=")


def habilitada_por_padrao(nome: str) -> bool:
    """Sem registro no catálogo: os objetos de exemplo valem; cópias e extras, não."""
    return nome in PROCEDURES and not eh_copia(nome)


class CatalogoSimulado:
    """As procedures simuladas, filtradas pelo catálogo (Fontes de dados): só o que está
    habilitado aparece no construtor e pode ser executado, com o uso escolhido pela TI."""

    def __init__(self, config: RepositorioCatalogoMemoria | None = None) -> None:
        self.config = config if config is not None else RepositorioCatalogoMemoria()

    def objetos_do_banco(self) -> list[ProcedureSimulada]:
        """Tudo o que o banco tem, habilitado ou não (a leitura dos metadados)."""
        return sorted(OBJETOS_DO_BANCO.values(), key=lambda p: p.nome)

    @staticmethod
    def _padrao(obj: ProcedureSimulada) -> ItemCatalogo:
        return ItemCatalogo(
            nome=obj.nome,
            habilitada=habilitada_por_padrao(obj.nome),
            tipo=obj.tipo,
            descricao=obj.descricao,
            parametros=obj.parametros,
            colunas=obj.colunas,
        )

    def item(self, nome: str) -> ItemCatalogo | None:
        """O que o catálogo diz do objeto (registro gravado ou o padrão)."""
        obj = OBJETOS_DO_BANCO.get(nome)
        if obj is None:
            return None
        return self.config.obter(nome) or self._padrao(obj)

    def itens(self) -> list[tuple[ProcedureSimulada, ItemCatalogo]]:
        """Cada objeto do banco com o que o catálogo diz dele (uma leitura só do catálogo)."""
        gravados = {i.nome: i for i in self.config.listar()}
        return [(o, gravados.get(o.nome) or self._padrao(o)) for o in self.objetos_do_banco()]

    @staticmethod
    def _como_ativa(obj: ProcedureSimulada, item: ItemCatalogo) -> ProcedureSimulada | None:
        if not item.habilitada:
            return None
        return replace(obj, tipo=item.tipo, descricao=item.descricao or obj.descricao)

    def _ativa(self, nome: str) -> ProcedureSimulada | None:
        obj, item = OBJETOS_DO_BANCO.get(nome), self.item(nome)
        return self._como_ativa(obj, item) if obj and item else None

    def procedures(self) -> list[ProcedureSimulada]:
        """Só as habilitadas, com o uso e a descrição do catálogo."""
        ativas = (self._como_ativa(o, i) for o, i in self.itens())
        return [p for p in ativas if p is not None]

    def testar(self, nome: str, parametros: Mapping[str, Any]) -> list[Linha]:
        """Teste pela tela Fontes de dados, mesmo antes de habilitar. Só leitura: a TI escolhe
        o uso, e uma ação (que grava) não é testada aqui."""
        obj, item = OBJETOS_DO_BANCO.get(nome), self.item(nome)
        if obj is None or item is None or item.tipo not in TIPOS_DO_FORMULARIO:
            raise ProcedureNaoLiberada(nome)
        desconhecidos = set(parametros) - set(obj.parametros)
        if desconhecidos:
            raise ProcedureNaoLiberada(f"{nome}: parâmetros desconhecidos {sorted(desconhecidos)}")
        return obj.executar(parametros)

    def executar(self, nome: str, parametros: Mapping[str, Any]) -> list[Linha]:
        proc = self._ativa(nome)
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
        proc = self._ativa(nome)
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
        proc = self._ativa(nome)
        if proc is None or proc.tipo != "lista":
            raise ProcedureNaoLiberada(nome)
        return self.executar(nome, parametros)

    def consultar(self, nome: str, parametros: Mapping[str, Any]) -> Linha | None:
        """Consulta (botão do formulário): a primeira linha devolvida, ou nada."""
        proc = self._ativa(nome)
        if proc is None or proc.tipo != "consulta":
            raise ProcedureNaoLiberada(nome)
        linhas = self.executar(nome, parametros)
        return linhas[0] if linhas else None
