"""Dados de exemplo do protótipo (pessoas fictícias e o processo TIC.01)."""

from typing import Any

from app.construtor.definicao import Processo
from app.infra.funcoes import Funcao
from app.infra.usuarios import RegistroUsuario


def usuarios_exemplo() -> list[RegistroUsuario]:
    dominio = "exemplo.com.br"
    pessoas = [
        ("ana.ribeiro", "Ana Ribeiro"),  # gerente de loja
        ("bruno.costa", "Bruno Costa"),  # Gerência Comercial
        ("carla.souza", "Carla Souza"),  # RH
        ("diego.lima", "Diego Lima"),  # compras
    ]
    return [
        RegistroUsuario(id=i, login=login, nome=nome, email=f"{login}@{dominio}")
        for i, (login, nome) in enumerate(pessoas, start=1)
    ]


def funcoes_exemplo() -> list[Funcao]:
    return [
        Funcao(
            id="gerencia_comercial",
            nome="Gerência Comercial",
            membros=("bruno.costa",),
            tem_subfuncao=True,
        ),
        Funcao(id="rh", nome="RH", membros=("carla.souza",)),
        Funcao(id="compras", nome="Compras", membros=("diego.lima",)),
    ]


def _sim_nao(id_: str, rotulo: str, rotulo_sim: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": id_,
        "tipo": "escolha_unica",
        "rotulo": rotulo,
        "obrigatorio": True,
        "padrao": "sim",
        "opcoes": [{"valor": "sim", "rotulo": rotulo_sim}, {"valor": "nao", "rotulo": "Não"}],
        **extra,
    }


# TIC.01 — Solicitação de acesso de funcionário (recriado a partir da plataforma atual).
# O campo "Senha de Rede" da plataforma atual foi deixado de fora de propósito:
# o formulário não deve coletar senhas (ficariam gravadas nos dados e no histórico).
TIC01: dict[str, Any] = {
    "codigo": "TIC.01",
    "nome": "Solicitação de acesso de funcionário",
    "area": "TI",
    "descricao": "Libera desconto de funcionário, LINX, e-mail gerencial, BPM e Wi-Fi.",
    "palavrasBusca": [
        "acesso", "acessos", "liberar", "funcionario", "funcionaria", "nova", "novo",
        "admissao", "contratacao", "linx", "wifi", "wi-fi", "email", "desconto", "bpm",
    ],
    "versao": 1,
    "formulario": {
        "passos": [
            {
                "titulo": "Solicitação",
                "secoes": [
                    {
                        "campos": [
                            {
                                "id": "requisicao_nome",
                                "tipo": "texto",
                                "rotulo": "Requisição - Nome",
                                "ajuda": "Preenchido pelo sistema com quem está pedindo.",
                                "somenteLeitura": True,
                                "padrao": "$solicitante.login",
                            },
                            {
                                "id": "requisicao_data",
                                "tipo": "data",
                                "rotulo": "Requisição - Data",
                                "ajuda": "Data de abertura do pedido.",
                                "somenteLeitura": True,
                                "padrao": "$hoje",
                            },
                            {
                                "id": "tipo_funcionario",
                                "tipo": "escolha_unica",
                                "rotulo": "Tipo Funcionário",
                                "ajuda": "Loja: trabalha numa filial. Matriz: escritório.",
                                "obrigatorio": True,
                                "padrao": "loja",
                                "opcoes": [
                                    {"valor": "loja", "rotulo": "Funcionário Loja"},
                                    {"valor": "matriz", "rotulo": "Funcionário Matriz"},
                                ],
                            },
                            {
                                "id": "filial",
                                "tipo": "lista",
                                "rotulo": "Filial Origem",
                                "ajuda": "Filial onde a pessoa trabalha.",
                                "obrigatorio": True,
                                "lista": {
                                    "procedure": "TIC01_LISTA_FILIAIS",
                                    "parametros": {"@tipo_funcionario": "tipo_funcionario"},
                                },
                            },
                        ]
                    }
                ],
            },
            {
                "titulo": "Funcionário",
                "secoes": [
                    {
                        "titulo": "Funcionário",
                        "campos": [
                            {
                                "id": "funcionario",
                                "tipo": "lista",
                                "rotulo": "Nome Funcionário",
                                "obrigatorio": True,
                                "largura": 2,
                                "lista": {
                                    "procedure": "TIC01_LISTA_FUNCIONARIOS",
                                    "parametros": {"@filial": "filial"},
                                    "preenche": {
                                        "cpf": "funcionario_cpf",
                                        "chapa": "funcionario_chapa",
                                        "cargo": "funcionario_cargo",
                                        "email": "funcionario_email",
                                    },
                                },
                            },
                            {
                                "id": "funcionario_cpf",
                                "tipo": "texto",
                                "rotulo": "Funcionário CPF",
                                "ajuda": "Vem do cadastro do funcionário.",
                                "somenteLeitura": True,
                            },
                            {
                                "id": "funcionario_chapa",
                                "tipo": "texto",
                                "rotulo": "Funcionário Chapa",
                                "ajuda": "Vem do cadastro do funcionário.",
                                "somenteLeitura": True,
                            },
                            {
                                "id": "funcionario_cargo",
                                "tipo": "texto",
                                "rotulo": "Funcionário Cargo",
                                "ajuda": "Vem do cadastro do funcionário.",
                                "somenteLeitura": True,
                            },
                            {
                                "id": "funcionario_email",
                                "tipo": "texto",
                                "rotulo": "Funcionário E-mail",
                                "somenteLeitura": True,
                            },
                            {
                                "id": "email_alternativo",
                                "tipo": "texto",
                                "rotulo": "Caso deseje alterar o e-mail, digite-o abaixo",
                            },
                        ],
                    }
                ],
            },
            {
                "titulo": "Acessos",
                "secoes": [
                    {
                        "titulo": "Acessos",
                        "campos": [
                            _sim_nao(
                                "desconto",
                                "Liberar para desconto funcionário",
                                "Liberar para desconto funcionário",
                            ),
                            _sim_nao(
                                "linx", "Liberar Funcionário no LINX", "Liberar Funcionário no LINX"
                            ),
                            _sim_nao(
                                "email_gerencial",
                                "Solicitar criação de e-mail gerencial",
                                "Criação e-mail gerencial",
                            ),
                            _sim_nao("bpm", "Solicitar acesso ao BPM", "Solicitar acesso ao BPM"),
                            {
                                "id": "apelido_linx",
                                "tipo": "texto",
                                "rotulo": "Apelido no LINX",
                                "obrigatorio": True,
                                "mostrarQuando": {"campo": "linx", "op": "=", "valor": "sim"},
                            },
                        ],
                    },
                    {
                        "titulo": "Wi-Fi",
                        "campos": [
                            _sim_nao("wifi", "Acesso Wi-Fi", "Solicitar acesso"),
                            {
                                "id": "mac_address",
                                "tipo": "texto",
                                "rotulo": "MAC Address do celular",
                                "ajuda": "Formato: AA:BB:CC:DD:EE:FF",
                                "obrigatorio": True,
                                "mostrarQuando": {"campo": "wifi", "op": "=", "valor": "sim"},
                            },
                            {
                                "id": "orientacoes_mac",
                                "tipo": "informativo",
                                "rotulo": "Como encontrar o MAC Address",
                                "largura": 3,
                                "mostrarQuando": {"campo": "wifi", "op": "=", "valor": "sim"},
                                "texto": (
                                    "Android: instale o aplicativo “What's my MAC Address” da "
                                    "Play Store; ao abrir, ele mostra o número na primeira "
                                    "caixa.\niPhone: Ajustes › Geral › Sobre › Endereço Wi-Fi."
                                ),
                            },
                        ],
                    },
                ],
            },
        ]
    },
    # TIC.01 não tem aprovação: enviou, a automação libera os acessos
    "etapas": [
        {"id": "inicio", "tipo": "inicio", "titulo": "Início"},
        {
            "id": "liberar_acessos",
            "tipo": "automacao",
            "titulo": "Liberação dos acessos",
            "procedure": "TIC01_LIBERA_ACESSOS",
            "parametros": {
                "@protocolo": "$protocolo",
                "@chapa": "funcionario_chapa",
                "@desconto": "desconto",
                "@linx": "linx",
                "@apelido_linx": "apelido_linx",
                "@email_gerencial": "email_gerencial",
                "@bpm": "bpm",
                "@wifi": "wifi",
                "@mac_address": "mac_address",
            },
        },
        {"id": "fim", "tipo": "fim", "titulo": "Fim"},
    ],
}  # fmt: skip


_SO_LOJA = {"campo": "tipo_alteracao", "op": "=", "valor": "loja"}
_SO_CROSS = {"campo": "tipo_alteracao", "op": "=", "valor": "cross_vitrine"}
_UMA = {"campo": "altera_ticket", "op": "=", "valor": "uma"}
_VARIAS = {"campo": "altera_ticket", "op": "=", "valor": "varias"}
_ENTRE_LOJAS = {"campo": "vendedor_entre_lojas", "op": "=", "valor": "sim"}
_MESMA_LOJA = {"campo": "vendedor_entre_lojas", "op": "=", "valor": "nao"}

_COLUNA_VENDEDORA = {
    "id": "nova_vendedora",
    "tipo": "lista",
    "rotulo": "Nova vendedora",
    "obrigatorio": True,
    "lista": {"procedure": "CML01_LISTA_VENDEDORAS_REDE"},
}

# CML.01 — Alteração de Vendedores nos Tickets (recriado a partir da plataforma atual).
# Fora do protótipo por ora: o lote de pedidos Omni e os botões "Validar pedido" /
# "Carrega itens do ticket" (viram listas e validações por procedure no MVP).
CML01: dict[str, Any] = {
    "codigo": "CML.01",
    "nome": "Alteração de Vendedores nos Tickets",
    "area": "Comercial",
    "descricao": "Troca a vendedora de um ticket da loja ou de um pedido Cross/Vitrine.",
    "palavrasBusca": [
        "vendedor", "vendedora", "vendedores", "trocar", "alterar", "alteracao", "ticket",
        "tickets", "venda", "comissao", "cross", "vitrine", "pedido", "omni",
    ],
    "versao": 1,
    "formulario": {
        "passos": [
            {
                "titulo": "Solicitação",
                "secoes": [
                    {
                        "campos": [
                            {
                                "id": "requisicao_nome", "tipo": "texto",
                                "rotulo": "Requisição - Nome", "somenteLeitura": True,
                                "padrao": "$solicitante.login",
                                "ajuda": "Preenchido pelo sistema com quem está pedindo.",
                            },
                            {
                                "id": "requisicao_data", "tipo": "data",
                                "rotulo": "Requisição - Data", "somenteLeitura": True,
                                "padrao": "$hoje",
                            },
                            {
                                "id": "filial", "tipo": "lista", "rotulo": "Filial Origem",
                                "obrigatorio": True,
                                "lista": {"procedure": "CML01_LISTA_FILIAIS"},
                            },
                            {
                                "id": "tipo_alteracao", "tipo": "escolha_unica",
                                "rotulo": "Tipo alteração", "obrigatorio": True, "padrao": "loja",
                                "opcoes": [
                                    {"valor": "loja", "rotulo": "Loja"},
                                    {"valor": "cross_vitrine", "rotulo": "Pedido Cross ou Vitrine"},
                                ],
                            },
                            {
                                "id": "vendedor_entre_lojas", "tipo": "escolha_unica",
                                "rotulo": "Vendedor Entre Lojas", "obrigatorio": True,
                                "padrao": "nao",
                                "opcoes": [
                                    {"valor": "sim", "rotulo": "Sim"},
                                    {"valor": "nao", "rotulo": "Não"},
                                ],
                            },
                            {
                                "id": "observacao_entre_lojas", "tipo": "informativo",
                                "rotulo": "Observação Entre Lojas",
                                "texto": (
                                    "Caso o vendedor seja de outra filial e apenas esteja "
                                    "fazendo um suporte nessa filial, sinalize no campo com "
                                    "“Sim”; caso o vendedor seja da própria loja, selecione “Não”."
                                ),
                            },
                        ]
                    }
                ],
            },
            {
                "titulo": "Pedidos",
                "secoes": [
                    {
                        "titulo": "Ticket da loja",
                        "campos": [
                            {
                                "id": "ticket", "tipo": "lista", "rotulo": "Data Ticket e Valor",
                                "obrigatorio": True, "largura": 3, "mostrarQuando": _SO_LOJA,
                                "ajuda": "Tickets do período de comissionamento do mês.",
                                "lista": {
                                    "procedure": "CML01_LISTA_TICKETS",
                                    "parametros": {"@filial": "filial"},
                                    "preenche": {"vendedora_atual": "vendedora_atual"},
                                },
                            },
                            {
                                "id": "vendedora_atual", "tipo": "texto",
                                "rotulo": "Vendedora atual", "somenteLeitura": True,
                                "mostrarQuando": _SO_LOJA,
                            },
                            {
                                "id": "altera_ticket", "tipo": "escolha_unica",
                                "rotulo": "Altera Ticket", "obrigatorio": True, "padrao": "uma",
                                "largura": 2, "mostrarQuando": _SO_LOJA,
                                "opcoes": [
                                    {"valor": "uma", "rotulo": "Somente UMA vendedora por ticket"},
                                    {"valor": "varias",
                                     "rotulo": "Mais de uma vendedora por ticket"},
                                ],
                            },
                            {
                                "id": "nova_vendedora", "tipo": "lista", "rotulo": "Nova vendedora",
                                "obrigatorio": True,
                                "mostrarQuando": {"e": [_SO_LOJA, _UMA, _MESMA_LOJA]},
                                "lista": {
                                    "procedure": "CML01_LISTA_VENDEDORAS",
                                    "parametros": {"@filial": "filial"},
                                },
                            },
                            {
                                "id": "nova_vendedora_entre_lojas", "tipo": "lista",
                                "rotulo": "Nova vendedora Entre lojas", "obrigatorio": True,
                                "ajuda": "Vendedoras de todas as lojas.",
                                "mostrarQuando": {"e": [_SO_LOJA, _UMA, _ENTRE_LOJAS]},
                                "lista": {"procedure": "CML01_LISTA_VENDEDORAS_REDE"},
                            },
                            {
                                "id": "itens", "tipo": "tabela", "rotulo": "Produto x Vendedora",
                                "obrigatorio": True, "largura": 3,
                                "ajuda": "Uma linha por item do ticket que muda de vendedora.",
                                "mostrarQuando": {"e": [_SO_LOJA, _VARIAS]},
                                "colunas": [
                                    {"id": "codigo_barras", "tipo": "texto",
                                     "rotulo": "Código de Barras", "obrigatorio": True},
                                    {"id": "item", "tipo": "texto", "rotulo": "Item da Venda"},
                                    _COLUNA_VENDEDORA,
                                ],
                            },
                        ],
                    },
                    {
                        "titulo": "Pedido Cross/Vitrine",
                        "campos": [
                            {
                                "id": "orientacao_pedido", "tipo": "informativo",
                                "rotulo": "Orientação para digitar o pedido", "largura": 3,
                                "mostrarQuando": _SO_CROSS,
                                "texto": (
                                    "Pedidos do site podem sofrer “split”, quando um pedido é "
                                    "dividido em outros por questões logísticas. Digite o número "
                                    "do pedido principal."
                                ),
                            },
                            {
                                "id": "pedidos_cross", "tipo": "tabela",
                                "rotulo": "Pedido Cross/Vitrine x Vendedora", "obrigatorio": True,
                                "largura": 3, "mostrarQuando": _SO_CROSS,
                                "colunas": [
                                    {"id": "pedido", "tipo": "texto",
                                     "rotulo": "Pedido Cross/Vitrine", "obrigatorio": True},
                                    _COLUNA_VENDEDORA,
                                ],
                            },
                        ],
                    },
                ],
            },
            {
                "titulo": "Evidências",
                "secoes": [
                    {
                        "titulo": "Evidências para Alteração de Vendedores",
                        "campos": [
                            {
                                "id": "evidencias", "tipo": "anexo",
                                "rotulo": "Fotos de evidência", "largura": 3,
                                "ajuda": "Até 10 fotos (cupom, tela do sistema, conversa).",
                            },
                            {
                                "id": "dica", "tipo": "informativo", "rotulo": "Dica",
                                "largura": 3,
                                "texto": (
                                    "Descreva o motivo da alteração de vendedor(a) de CADA um "
                                    "dos pedidos. Exemplo:\n123456789-01 - Vendedora 001 não "
                                    "estava com o nome no sistema no dia da venda;"
                                ),
                            },
                            {
                                "id": "motivo", "tipo": "texto_longo",
                                "rotulo": "Motivo da Alteração dos Pedidos", "obrigatorio": True,
                                "largura": 3,
                            },
                        ],
                    }
                ],
            },
        ]
    },
    "etapas": [
        {"id": "inicio", "tipo": "inicio", "titulo": "Início"},
        {
            "id": "aprovacao_gerencia",
            "tipo": "aprovacao",
            "titulo": "Aprovação Gerência Comercial",
            # Gerência Comercial tem subfunção: vai só para quem tem a filial do pedido
            "responsavel": {
                "descricao": "Gerência Comercial",
                "funcao": "gerencia_comercial",
                "campoLoja": "filial",
            },
            "prazoDiasUteis": 2,
        },
        {
            "id": "alterar_vendedora",
            "tipo": "automacao",
            "titulo": "Alteração da vendedora",
            "procedure": "CML01_ALTERAR_VENDEDOR_VENDA_NEW",
            "parametros": {
                "@protocolo": "$protocolo",
                "@tipo_alteracao": "tipo_alteracao",
                "@filial": "filial",
                "@registro": "ticket",
                "@nova_vendedora": "nova_vendedora",
                "@nova_vendedora_entre_lojas": "nova_vendedora_entre_lojas",
                "@itens": "itens",
                "@pedidos": "pedidos_cross",
            },
        },
        {"id": "fim", "tipo": "fim", "titulo": "Fim"},
    ],
    # tabelas e colunas fictícias, só para mostrar a aba "Exportar dados"
    "exportacao": {
        "habilitada": True,
        "estrategia": "insert_update",
        "transacao": {
            "tabela": "dbo.EXP_CML01_PEDIDO",
            "colunas": {
                "$protocolo": "Protocolo", "$processo": "Processo",
                "$criado_em": "CriadoEm", "$status": "Situacao",
            },
        },
        "formulario": {
            "tabela": "dbo.EXP_CML01_FORMULARIO",
            "colunas": {
                "$protocolo": "Protocolo", "requisicao_nome": "Solicitante",
                "requisicao_data": "DataPedido", "filial": "FilialOrigem",
                "tipo_alteracao": "TipoAlteracao", "vendedor_entre_lojas": "EntreLojas",
                "ticket": "Ticket", "altera_ticket": "AlteraTicket",
                "nova_vendedora": "NovaVendedora",
                "nova_vendedora_entre_lojas": "NovaVendedoraOutraLoja",
            },
        },
        "itens": {
            "itens": {
                "tabela": "dbo.EXP_CML01_ITENS",
                "colunas": {
                    "$protocolo": "Protocolo", "$linha": "Linha",
                    "codigo_barras": "CodigoBarras", "nova_vendedora": "NovaVendedora",
                },
            },
            "pedidos_cross": {
                "tabela": "dbo.EXP_CML01_PEDIDOS",
                "colunas": {
                    "$protocolo": "Protocolo", "$linha": "Linha",
                    "pedido": "Pedido", "nova_vendedora": "NovaVendedora",
                },
            },
        },
    },
}  # fmt: skip


def processos_exemplo() -> list[Processo]:
    return [Processo.model_validate(TIC01), Processo.model_validate(CML01)]
