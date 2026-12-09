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
        ("eva.martins", "Eva Martins"),  # Supervisão Comercial
        ("gabriela.rocha", "Gabriela Rocha"),  # RH Rescisão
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
        # RHU.01 (desligamento)
        Funcao(
            id="gerencia_loja",
            nome="Gerência de Loja",
            membros=("ana.ribeiro",),
            tem_subfuncao=True,
        ),
        Funcao(
            id="supervisao_comercial",
            nome="Supervisão Comercial",
            membros=("eva.martins",),
            tem_subfuncao=True,
        ),
        Funcao(id="rh_rescisao", nome="RH Rescisão", membros=("gabriela.rocha",)),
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
    return [
        Processo.model_validate(TIC01),
        Processo.model_validate(CML01),
        Processo.model_validate(RHU01),
    ]


# RHU.01 — Desligamento de pessoal (recriado a partir do processo mais complexo da plataforma
# atual; pessoas, lojas e procedures fictícias). Dois inícios (a loja, ou a supervisão quando
# quem sai é gerente), campos por etapa, escalonamento por prazo vencido, laço de correção
# e a etapa que abre o RHU.03 (fica só no histórico enquanto o RHU.03 não existir).
_S_N = [{"valor": "S", "rotulo": "Sim"}, {"valor": "N", "rotulo": "Não"}]
_PD = {"campo": "forma_desligamento", "op": "=", "valor": "PD"}
_FD = {"campo": "forma_desligamento", "op": "=", "valor": "FD"}
_CUMPRE = {"campo": "cumprir_aviso", "op": "=", "valor": "S"}
_NAO_CUMPRE = {"campo": "cumprir_aviso", "op": "=", "valor": "N"}
_GERENCIAL = {"campo": "cargo_gerencial", "op": "=", "valor": "Sim"}
# uma lista só dos cargos de gerência (no antigo, cada desvio tinha a sua)
CARGOS_GERENCIAIS = ("GERENTE", "GERENTE LOJA", "GERENTE DE LOJA", "GERENTE ASSISTENTE")
_AVISO_EMAIL = {"@protocolo": "$protocolo", "@filial": "filial", "@colaborador": "funcionario"}
_RESCISAO = (
    "extrato_fgts",
    "trct",
    "comprovante_trct",
    "grrf",
    "comprovante_grrf",
    "chave_conectividade",
    "documentos_rescisao",
)
_LOJA = {"descricao": "Gerência de Loja", "funcao": "gerencia_loja", "campoLoja": "filial"}
_SUPERVISAO = {
    "descricao": "Supervisão Comercial",
    "funcao": "supervisao_comercial",
    "campoLoja": "filial",
}
_COMERCIAL = {
    "descricao": "Gerência Comercial",
    "funcao": "gerencia_comercial",
    "campoLoja": "filial",
}
_RH = {"descricao": "RH", "funcao": "rh"}
_RESC = {"descricao": "RH Rescisão", "funcao": "rh_rescisao"}


def _anexo(id_: str, rotulo: str, **extra: Any) -> dict[str, Any]:
    return {"id": id_, "tipo": "anexo", "rotulo": rotulo, **extra}


def _pos(coluna: float) -> dict[str, float]:
    return {"x": coluna, "y": 0}


RHU01: dict[str, Any] = {
    "codigo": "RHU.01",
    "nome": "Desligamento de pessoal",
    "area": "RH",
    "descricao": "Informar o desligamento de um funcionário (pediu demissão ou foi demitido).",
    "palavrasBusca": [
        "desligamento", "demissao", "demitir", "demitido", "pediu demissao", "rescisao",
        "aviso previo", "saida", "funcionario", "colaborador",
    ],
    "versao": 1,
    "funcaoCancelar": "rh_rescisao",
    "formulario": {"passos": [
        {"titulo": "Solicitação", "secoes": [
            {"titulo": "Quem sai", "campos": [
                {"id": "requisicao_nome", "tipo": "texto", "rotulo": "Requisição - Nome",
                 "somenteLeitura": True, "padrao": "$solicitante.nome"},
                {"id": "requisicao_data", "tipo": "data", "rotulo": "Requisição - Data",
                 "somenteLeitura": True, "padrao": "$hoje"},
                {"id": "filial", "tipo": "lista", "rotulo": "Filial Origem", "obrigatorio": True,
                 "ajuda": "Só as lojas que você atende.",
                 "lista": {"procedure": "RHU01_LISTA_FILIAIS_USUARIO",
                           "parametros": {"@usuario": "$solicitante.login"}}},
                {"id": "funcionario", "tipo": "lista", "rotulo": "Funcionário - Nome",
                 "obrigatorio": True, "largura": 2,
                 "lista": {"procedure": "RHU01_LISTA_FUNCIONARIOS_ATIVOS",
                           "parametros": {"@filial": "filial"},
                           "preenche": {
                               "cargo": "funcionario_cargo", "chapa": "funcionario_registro",
                               "sindicato": "sindicato", "data_trintidio": "data_trintidio",
                               "data_base": "data_base_sindicato", "dias_aviso": "dias_aviso",
                           }}},
                {"id": "funcionario_cargo", "tipo": "texto", "rotulo": "Funcionário - Cargo",
                 "somenteLeitura": True},
                {"id": "funcionario_registro", "tipo": "texto",
                 "rotulo": "Funcionário - Registro", "somenteLeitura": True},
                {"id": "cargo_gerencial", "tipo": "texto", "rotulo": "Cargo de gerência?",
                 "somenteLeitura": True,
                 "ajuda": "Decide quem acompanha o pedido (loja ou supervisão).",
                 "valoresPorCondicao": [
                     {"se": {"ou": [
                         {"campo": "funcionario_cargo", "op": "=", "valor": c}
                         for c in CARGOS_GERENCIAIS
                     ]}, "valor": "Sim"},
                     {"se": {"campo": "funcionario_cargo", "op": "preenchido"}, "valor": "Não"},
                 ]},
            ]},
            {"titulo": "Desligamento", "campos": [
                {"id": "forma_desligamento", "tipo": "escolha_unica",
                 "rotulo": "Forma de desligamento", "obrigatorio": True,
                 "opcoes": [{"valor": "PD", "rotulo": "Pediu demissão"},
                            {"valor": "FD", "rotulo": "Foi demitido"}]},
                {"id": "devolveu_uniforme", "tipo": "escolha_unica",
                 "rotulo": "Devolveu o uniforme?", "obrigatorio": True, "opcoes": _S_N},
                {"id": "cumprir_aviso", "tipo": "escolha_unica",
                 "rotulo": "Vai cumprir o aviso prévio?", "obrigatorio": True, "opcoes": _S_N},
                {"id": "descontar_aviso", "tipo": "escolha_unica",
                 "rotulo": "Descontar o aviso prévio?", "obrigatorio": True, "opcoes": _S_N,
                 "mostrarQuando": {"e": [_PD, _NAO_CUMPRE]}},
                {"id": "tipo_aviso", "tipo": "escolha_unica", "rotulo": "Tipo de aviso prévio",
                 "obrigatorio": True, "mostrarQuando": _FD,
                 "opcoes": [{"valor": "CHR", "rotulo": "Carga horária reduzida"},
                            {"valor": "7DM", "rotulo": "7 dias a menos"}]},
                {"id": "data_desligamento", "tipo": "data",
                 "rotulo": "Data do desligamento", "obrigatorio": True,
                 "dataMin": 0, "dataMax": 30, "ajuda": "De hoje até 30 dias para a frente."},
                {"id": "data_inicio_aviso", "tipo": "data", "rotulo": "Início do aviso prévio",
                 "obrigatorio": True, "dataMin": 1, "mostrarQuando": _CUMPRE,
                 "ajuda": "A partir de amanhã."},
                {"id": "data_fim_aviso", "tipo": "data", "rotulo": "Término do aviso prévio",
                 "dataMin": 1, "mostrarQuando": _CUMPRE},
            ]},
            {"titulo": "Dados do sindicato",
             "campos": [
                {"id": f, "tipo": "texto", "rotulo": r, "somenteLeitura": True,
                 # o próprio "sindicato" aparece pelo trintídio (não pode depender de si)
                 "mostrarQuando": {
                     "campo": "data_trintidio" if f == "sindicato" else "sindicato",
                     "op": "preenchido",
                 }}
                for f, r in (
                    ("sindicato", "Sindicato"),
                    ("data_trintidio", "Início do trintídio"),
                    ("data_base_sindicato", "Data-base do sindicato"),
                    ("dias_aviso", "Dias de aviso prévio"),
                )
             ] + [
                {"id": "msg_trintidio", "tipo": "informativo", "rotulo": "Atenção",
                 "largura": 3, "mostrarQuando": {"campo": "sindicato", "op": "preenchido"},
                 "texto": "O desligamento cai perto da data-base do sindicato (trintídio). "
                          "Confira com o RH antes de seguir."},
             ]},
            {"titulo": "Avaliação", "campos": [
                {"id": "motivo", "tipo": "escolha_unica", "rotulo": "Motivo do desligamento",
                 "obrigatorio": True,
                 "opcoes": [{"valor": m, "rotulo": m} for m in (
                     "Postura / Comportamento", "Perfil Pessoal", "Baixa Performance",
                     "Redução do Quadro", "Outros",
                 )]},
                {"id": "justificativa", "tipo": "texto_longo", "rotulo": "Justificativa",
                 "obrigatorio": True, "largura": 3},
                {"id": "solicita_substituicao", "tipo": "escolha_unica",
                 "rotulo": "Vai precisar de alguém no lugar?", "obrigatorio": True,
                 "opcoes": _S_N},
                {"id": "tipo_vaga", "tipo": "escolha_unica", "rotulo": "A vaga será",
                 "obrigatorio": True,
                 "mostrarQuando": {"campo": "solicita_substituicao", "op": "=", "valor": "S"},
                 "ajuda": "Externa: abre uma requisição de pessoal (RHU.03).",
                 "opcoes": [{"valor": "Interna", "rotulo": "Interna"},
                            {"valor": "Externa", "rotulo": "Externa"}]},
            ]},
            {"titulo": "Documentos", "campos": [
                _anexo("carta_demissao", "Carta de demissão", mostrarQuando=_PD),
                _anexo("carta_demissao_assinada", "Carta de demissão assinada",
                       mostrarQuando=_PD),
                _anexo("espelho_ponto", "Espelho de ponto"),
            ]},
        ]},
        {"titulo": "Aprovações", "secoes": [
            {"titulo": "Gerência", "campos": [
                {"id": "autoriza_substituicao", "tipo": "escolha_unica",
                 "rotulo": "Autoriza a substituição do colaborador?", "opcoes": _S_N},
            ]},
        ]},
        {"titulo": "GP Rescisão", "secoes": [
            {"titulo": "Aviso de desligamento", "campos": [
                _anexo("aviso_desligamento", "Aviso de desligamento"),
                {"id": "checklist_aviso", "tipo": "escolha_multipla", "rotulo": "Conferência",
                 "largura": 3,
                 "opcoes": [{"valor": v, "rotulo": v} for v in (
                     "Dados do colaborador conferidos", "Datas do aviso conferidas",
                     "Documentos da loja conferidos",
                 )]},
                _anexo("guia_exame_medico", "Guia do exame demissional"),
            ]},
            {"titulo": "Aviso assinado", "campos": [
                _anexo("aviso_assinado", "Aviso de desligamento assinado"),
                _anexo("exame_medico", "Exame demissional"),
            ]},
            {"titulo": "Rescisão", "campos": [
                _anexo("extrato_fgts", "Extrato do FGTS"),
                _anexo("trct", "TRCT"),
                _anexo("comprovante_trct", "Comprovante do TRCT"),
                _anexo("grrf", "GRRF"),
                _anexo("comprovante_grrf", "Comprovante da GRRF"),
                {"id": "chave_conectividade", "tipo": "texto", "rotulo": "Chave de conectividade"},
                _anexo("documentos_rescisao", "Outros documentos", largura=3),
            ]},
        ]},
    ]},
    "etapas": [
        {"id": "inicio_loja", "tipo": "inicio", "titulo": "Informar desligamento",
         "responsavel": _LOJA, "posicao": _pos(0),
         "campos": {"carta_demissao_assinada": "obrigatorio"}},
        {"id": "inicio_supervisao", "tipo": "inicio",
         "titulo": "Informar desligamento de gerente", "responsavel": _SUPERVISAO,
         "posicao": _pos(0), "campos": {"carta_demissao": "oculto"}},
        {"id": "pediu_demissao", "tipo": "regra", "titulo": "Foi demitido?", "se": _FD,
         "entao": "ger_aprovar", "senao": "programar_rescisao", "posicao": _pos(1)},
        {"id": "ger_aprovar", "tipo": "aprovacao", "titulo": "Aprovar desligamento",
         "responsavel": _COMERCIAL, "prazoDiasUteis": 2, "aoVencer": "rh_aprovar",
         "campos": {"autoriza_substituicao": "obrigatorio"}, "posicao": _pos(2)},
        {"id": "rh_aprovar", "tipo": "aprovacao", "titulo": "Aprovar desligamento (RH)",
         "responsavel": _RH, "prazoDiasUteis": 2, "aoVencer": "cargo_supervisora",
         "campos": {"autoriza_substituicao": "obrigatorio"}, "posicao": _pos(3)},
        {"id": "cargo_supervisora", "tipo": "regra", "titulo": "Quem sai é gerente?",
         "se": _GERENCIAL, "entao": "informar_diretoria", "senao": "informar_supervisao",
         "posicao": _pos(4)},
        {"id": "informar_supervisao", "tipo": "automacao", "titulo": "Avisar a supervisão",
         "procedure": "RHU01_AVISA_SUPERVISAO", "parametros": _AVISO_EMAIL, "posicao": _pos(5)},
        {"id": "supervisao_autorizar", "tipo": "aprovacao", "titulo": "Autorizar desligamento",
         "responsavel": _SUPERVISAO, "prazoDiasUteis": 2, "aoVencer": "informar_diretoria",
         "posicao": _pos(6)},
        {"id": "informar_diretoria", "tipo": "automacao",
         "titulo": "Avisar diretoria, comercial e RH", "procedure": "RHU01_AVISA_DIRETORIA",
         "parametros": _AVISO_EMAIL, "posicao": _pos(7)},
        {"id": "anexar_aviso", "tipo": "aprovacao", "titulo": "Anexar aviso de desligamento",
         "responsavel": _RESC, "prazoDiasUteis": 1, "posicao": _pos(8),
         "campos": {"aviso_desligamento": "obrigatorio", "checklist_aviso": "obrigatorio",
                    "guia_exame_medico": "editavel"}},
        {"id": "cargo_aviso", "tipo": "regra", "titulo": "Quem sai é gerente?",
         "se": _GERENCIAL, "entao": "sup_preencher_aviso", "senao": "loja_preencher_aviso",
         "posicao": _pos(9)},
        {"id": "loja_preencher_aviso", "tipo": "tarefa", "titulo": "Devolver aviso assinado",
         "responsavel": _LOJA, "prazoDiasUteis": 1, "posicao": _pos(10),
         "campos": {"aviso_assinado": "obrigatorio", "espelho_ponto": "obrigatorio",
                    "exame_medico": "editavel"}},
        {"id": "sup_preencher_aviso", "tipo": "tarefa", "titulo": "Devolver aviso assinado",
         "responsavel": _SUPERVISAO, "prazoDiasUteis": 1, "posicao": _pos(10),
         "campos": {"aviso_assinado": "obrigatorio", "espelho_ponto": "obrigatorio",
                    "exame_medico": "editavel"}},
        {"id": "programar_rescisao", "tipo": "aprovacao", "titulo": "Programar rescisão",
         "responsavel": _RESC, "prazoDiasUteis": 2, "posicao": _pos(11),
         "campos": {**{c: "editavel" for c in _RESCISAO}, "trct": "obrigatorio",
                    "extrato_fgts": "obrigatorio"}},
        {"id": "abrir_vaga", "tipo": "regra", "titulo": "Abrir vaga externa?",
         "se": {"e": [
             {"campo": "solicita_substituicao", "op": "=", "valor": "S"},
             {"campo": "tipo_vaga", "op": "=", "valor": "Externa"},
             {"campo": "autoriza_substituicao", "op": "!=", "valor": "N"},
         ]},
         "entao": "abrir_rhu03", "senao": "cargo_homolog", "posicao": _pos(12)},
        {"id": "abrir_rhu03", "tipo": "subprocesso", "titulo": "Abrir requisição de pessoal",
         "processoDestino": "RHU.03", "posicao": _pos(13),
         "parametros": {"filial": "filial", "cargo": "funcionario_cargo",
                        "chapa_substituido": "funcionario_registro",
                        "nome_substituido": "funcionario", "data_requisicao": "$hoje"}},
        {"id": "cargo_homolog", "tipo": "regra", "titulo": "Quem sai é gerente?",
         "se": _GERENCIAL, "entao": "sup_homolog", "senao": "loja_homolog",
         "posicao": _pos(14)},
        {"id": "loja_homolog", "tipo": "aprovacao", "titulo": "Conferir homologação",
         "responsavel": _LOJA, "prazoDiasUteis": 2, "aoReprovar": "corrigir_pendencias",
         "posicao": _pos(15)},
        {"id": "sup_homolog", "tipo": "aprovacao", "titulo": "Conferir homologação",
         "responsavel": _SUPERVISAO, "prazoDiasUteis": 2, "aoReprovar": "corrigir_pendencias",
         "posicao": _pos(15)},
        {"id": "corrigir_pendencias", "tipo": "tarefa", "titulo": "Corrigir pendências",
         "responsavel": _RESC, "prazoDiasUteis": 2, "posicao": _pos(16),
         "campos": {c: "editavel" for c in _RESCISAO}},
        {"id": "informar_fim", "tipo": "automacao", "titulo": "Avisar o fim do desligamento",
         "procedure": "RHU01_AVISA_FINALIZACAO", "parametros": _AVISO_EMAIL,
         "posicao": _pos(16)},
        {"id": "fim", "tipo": "fim", "titulo": "Desligamento concluído", "posicao": _pos(17)},
    ],
    "transicoes": [
        ["inicio_loja", "pediu_demissao"],
        ["inicio_supervisao", "pediu_demissao"],
        ["ger_aprovar", "cargo_supervisora"],
        ["rh_aprovar", "cargo_supervisora"],
        ["informar_supervisao", "supervisao_autorizar"],
        ["supervisao_autorizar", "informar_diretoria"],
        ["informar_diretoria", "anexar_aviso"],
        ["anexar_aviso", "cargo_aviso"],
        ["loja_preencher_aviso", "programar_rescisao"],
        ["sup_preencher_aviso", "programar_rescisao"],
        ["programar_rescisao", "abrir_vaga"],
        ["abrir_rhu03", "cargo_homolog"],
        ["loja_homolog", "fim"],
        ["sup_homolog", "informar_fim"],
        ["informar_fim", "fim"],
        ["corrigir_pendencias", "programar_rescisao"],
    ],
}  # fmt: skip
