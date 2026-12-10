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
        ("diego.lima", "Diego Lima"),  # sem função
        ("eva.martins", "Eva Martins"),  # Supervisão Comercial
        ("gabriela.rocha", "Gabriela Rocha"),  # RH Rescisão
        ("fernanda.alves", "Fernanda Alves"),  # Customer Experience
        ("igor.santos", "Igor Santos"),  # Customer Experience Gerência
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
        # CML.04 (vale-troca e bonificação)
        Funcao(id="customer_experience", nome="Customer Experience", membros=("fernanda.alves",)),
        Funcao(id="cx_gerencia", nome="Customer Experience Gerência", membros=("igor.santos",)),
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
        Processo.model_validate(CML04),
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


# CML.04 — Vale-troca e bonificação (recriado a partir da plataforma atual; clientes, vendas e
# procedures fictícios). Dois inícios (Customer Experience ou a loja), a troca calcula o bônus
# a partir dos itens da venda, a bonificação só informa o valor. Bonificação e troca com 100%
# de bônus passam pela aprovação da gerência de CX; aprovado, a automação gera o vale e o
# código volta para o pedido. A troca com bônus menor que 100% termina sem aprovação (como no
# antigo). Os e-mails de aprovado e reprovado são os do próprio sistema.
_TROCA = {"campo": "tipo_solicitacao", "op": "=", "valor": "troca"}
_BONIFICACAO = {"campo": "tipo_solicitacao", "op": "=", "valor": "bonificacao"}
_CX = {"descricao": "Customer Experience", "funcao": "customer_experience"}
_CX_GERENCIA = {"descricao": "Customer Experience Gerência", "funcao": "cx_gerencia"}
_VALE_OCULTO = {"codigo_vale": "oculto", "mensagem_vale": "oculto"}


def _lido(id_: str, rotulo: str, tipo: str = "numero", **extra: Any) -> dict[str, Any]:
    """Componente que só mostra o que um botão ou uma lista trouxe."""
    return {"id": id_, "tipo": tipo, "rotulo": rotulo, "somenteLeitura": True, **extra}


def _coluna(id_: str, rotulo: str) -> dict[str, Any]:
    return {"id": id_, "tipo": "texto", "rotulo": rotulo}


CML04: dict[str, Any] = {
    "codigo": "CML.04",
    "nome": "Vale-troca e bonificação",
    "area": "Comercial",
    "descricao": "Pedir um vale-troca com bônus ou uma bonificação para um cliente.",
    "palavrasBusca": [
        "vale", "vale troca", "vale-troca", "troca", "bonificacao", "bonus", "cupom",
        "gift card", "cliente", "devolucao", "credito",
    ],
    "versao": 1,
    "formulario": {"passos": [
        {"titulo": "Solicitação", "secoes": [
            {"campos": [
                _lido("requisicao_nome", "Requisição - Nome", "texto", padrao="$solicitante.nome"),
                _lido("requisicao_data", "Requisição - Data", "data", padrao="$hoje"),
                {"id": "filial", "tipo": "lista", "rotulo": "Filial Origem", "obrigatorio": True,
                 "ajuda": "Só as lojas que você atende.",
                 "lista": {"procedure": "CML04_LISTA_FILIAIS_USUARIO",
                           "parametros": {"@usuario": "$solicitante.login"}}},
                {"id": "tipo_solicitacao", "tipo": "escolha_unica",
                 "rotulo": "Troca ou bonificação?", "obrigatorio": True, "largura": 3,
                 "opcoes": [{"valor": "troca", "rotulo": "Troca"},
                            {"valor": "bonificacao", "rotulo": "Bonificação"}]},
            ]},
        ]},
        {"titulo": "Troca", "secoes": [
            {"titulo": "Ticket ou pedido", "campos": [
                {"id": "venda", "tipo": "lista", "rotulo": "Pesquisa ticket/pedido",
                 "obrigatorio": True, "largura": 3, "mostrarQuando": _TROCA,
                 "ajuda": "Vendas da loja escolhida.",
                 "lista": {"procedure": "CML04_LISTA_VENDAS",
                           "parametros": {"@filial": "filial"},
                           "preenche": {"nome_cliente": "cliente_nome",
                                        "cpf_cliente": "cliente_cpf", "email": "cliente_email",
                                        "nf_troca": "nf_troca",
                                        "serie_nf": "serie_nf"}}},
                _lido("cliente_nome", "Nome do cliente", "texto", mostrarQuando=_TROCA),
                _lido("cliente_cpf", "CPF do cliente", "texto", mostrarQuando=_TROCA),
                _lido("cliente_email", "E-mail do cliente", "texto", mostrarQuando=_TROCA),
                _lido("nf_troca", "NF da venda", "texto", mostrarQuando=_TROCA),
                _lido("serie_nf", "Série da NF", "texto", mostrarQuando=_TROCA),
            ]},
            {"titulo": "Parcelas e itens", "campos": [
                {"id": "carregar_parcelas", "tipo": "consulta", "rotulo": "Carregar parcelas",
                 "obrigatorio": True, "mostrarQuando": _TROCA,
                 "lista": {"procedure": "CML04_PARCELAS_VENDA",
                           "parametros": {"@venda": "venda"},
                           "preenche": {"parcelas": "parcelas"}}},
                {"id": "parcelas", "tipo": "tabela", "rotulo": "Parcelas da venda",
                 "somenteLeitura": True, "largura": 3, "mostrarQuando": _TROCA,
                 "colunas": [_coluna("ticket", "Ticket/Pedido"),
                             _coluna("pagamento", "Forma de pagamento"),
                             _coluna("valor", "Valor da parcela")]},
                {"id": "carregar_itens", "tipo": "consulta", "rotulo": "Carregar itens",
                 "obrigatorio": True, "mostrarQuando": _TROCA,
                 "lista": {"procedure": "CML04_ITENS_VENDA",
                           "parametros": {"@venda": "venda"},
                           "preenche": {"itens": "itens_venda", "valor_troca": "valor_troca",
                                        "soma_frete": "soma_frete"}}},
                {"id": "itens_venda", "tipo": "tabela", "rotulo": "Itens da venda",
                 "somenteLeitura": True, "largura": 3, "mostrarQuando": _TROCA,
                 "colunas": [_coluna("produto", "Produto"),
                             _coluna("ticket", "Ticket/Pedido"), _coluna("grade", "Grade"),
                             _coluna("cor", "Cor"), _coluna("quantidade", "Quantidade"),
                             _coluna("desconto", "Desconto"), _coluna("frete", "Frete"),
                             _coluna("valor", "Valor do produto")]},
                _lido("valor_troca", "Valor da troca", mostrarQuando=_TROCA,
                      ajuda="Soma do valor dos produtos."),
                _lido("soma_frete", "Soma do frete", mostrarQuando=_TROCA),
            ]},
            {"titulo": "Cálculo do vale", "campos": [
                {"id": "adiciona_frete", "tipo": "escolha_unica", "rotulo": "Adiciona frete?",
                 "obrigatorio": True, "padrao": "N", "mostrarQuando": _TROCA,
                 "opcoes": [{"valor": "S", "rotulo": "Sim"}, {"valor": "N", "rotulo": "Não"}]},
                {"id": "percentual_bonus", "tipo": "lista", "rotulo": "% de bônus do vale-troca",
                 "obrigatorio": True, "mostrarQuando": _TROCA,
                 "ajuda": "Com 100%, o pedido passa pela aprovação da gerência de CX.",
                 "lista": {"procedure": "CML04_LISTA_PERCENTUAIS"}},
                {"id": "saldo_vale_troca", "tipo": "numero", "rotulo": "Saldo de vale-troca",
                 "padrao": 0, "mostrarQuando": _TROCA,
                 "ajuda": "Saldo que o cliente já tem em vale-troca (0 se não tiver)."},
                {"id": "calcular", "tipo": "consulta", "rotulo": "Calcular vale",
                 "obrigatorio": True, "largura": 3, "mostrarQuando": _TROCA,
                 "lista": {"procedure": "CML04_CALCULA_VALE",
                           "parametros": {"@percentual": "percentual_bonus",
                                          "@valor_troca": "valor_troca",
                                          "@soma_frete": "soma_frete",
                                          "@adiciona_frete": "adiciona_frete",
                                          "@saldo_vale_troca": "saldo_vale_troca"},
                           "preenche": {"bonus": "valor_bonus", "saldo_bonus": "saldo_bonus",
                                        "total_troca": "valor_total_troca",
                                        "valor_cupom": "valor_cupom"}}},
                _lido("valor_bonus", "Valor do bônus", mostrarQuando=_TROCA),
                _lido("saldo_bonus", "Saldo do bônus", mostrarQuando=_TROCA),
                _lido("valor_total_troca", "Valor total da troca", mostrarQuando=_TROCA),
                _lido("valor_cupom", "Valor do cupom de troca", mostrarQuando=_TROCA),
            ]},
        ]},
        {"titulo": "Bonificação", "secoes": [
            {"titulo": "Cliente", "campos": [
                {"id": "cliente", "tipo": "lista", "rotulo": "Busca cliente",
                 "obrigatorio": True, "largura": 3, "mostrarQuando": _BONIFICACAO,
                 "lista": {"procedure": "CML04_LISTA_CLIENTES",
                           "preenche": {"nome": "bon_cliente_nome", "cpf": "bon_cliente_cpf",
                                        "celular": "bon_cliente_celular"}}},
                _lido("bon_cliente_nome", "Nome do cliente", "texto", mostrarQuando=_BONIFICACAO),
                _lido("bon_cliente_cpf", "CPF do cliente", "texto", mostrarQuando=_BONIFICACAO),
                _lido("bon_cliente_celular", "Celular do cliente", "texto",
                      mostrarQuando=_BONIFICACAO),
                {"id": "valor_bonificacao", "tipo": "numero", "rotulo": "Valor da bonificação",
                 "obrigatorio": True, "mostrarQuando": _BONIFICACAO},
            ]},
        ]},
        {"titulo": "Motivo", "secoes": [
            {"campos": [
                {"id": "motivo", "tipo": "lista", "rotulo": "Motivo da solicitação",
                 "obrigatorio": True, "largura": 2,
                 "lista": {"procedure": "CML04_LISTA_MOTIVOS",
                           "parametros": {"@tipo": "tipo_solicitacao"}}},
                {"id": "obs_motivo", "tipo": "texto_longo", "rotulo": "Observação do motivo",
                 "largura": 3},
            ]},
        ]},
        {"titulo": "Aprovação e vale", "secoes": [
            {"titulo": "Aprovação", "campos": [
                {"id": "observacao_aprovacao", "tipo": "texto_longo",
                 "rotulo": "Observação da aprovação", "largura": 3},
            ]},
            {"titulo": "Vale gerado", "campos": [
                _lido("codigo_vale", "Código do vale", "texto"),
                _lido("mensagem_vale", "Mensagem do vale", "texto", largura=2),
            ]},
        ]},
    ]},
    "etapas": [
        {"id": "inicio_cx", "tipo": "inicio", "titulo": "Informar dados do vale-troca",
         "responsavel": _CX, "posicao": _pos(0), "campos": _VALE_OCULTO},
        {"id": "inicio_loja", "tipo": "inicio", "titulo": "Informar dados do vale-troca (loja)",
         "responsavel": _LOJA, "posicao": _pos(0), "campos": _VALE_OCULTO},
        {"id": "e_troca", "tipo": "regra", "titulo": "É bonificação?", "se": _BONIFICACAO,
         "entao": "aprovar", "senao": "bonus_100", "posicao": _pos(1)},
        {"id": "bonus_100", "tipo": "regra", "titulo": "Bônus de 100%?",
         "se": {"campo": "percentual_bonus", "op": "=", "valor": "100"},
         "entao": "aprovar", "senao": "fim", "posicao": _pos(2)},
        {"id": "aprovar", "tipo": "aprovacao", "titulo": "Aprovar vale",
         "responsavel": _CX_GERENCIA, "prazoDiasUteis": None, "posicao": _pos(3),
         "campos": {"observacao_aprovacao": "editavel"}},
        {"id": "gerar_vale", "tipo": "automacao", "titulo": "Gerar o vale",
         "procedure": "CML04_GERA_VALE", "posicao": _pos(4),
         "parametros": {"@protocolo": "$protocolo", "@tipo": "tipo_solicitacao",
                        "@cpf_troca": "cliente_cpf", "@cpf_bonificacao": "bon_cliente_cpf",
                        "@valor_bonus": "valor_bonus",
                        "@valor_bonificacao": "valor_bonificacao"},
         "saidas": {"codigo_vale": "codigo_vale", "mensagem": "mensagem_vale"}},
        {"id": "fim", "tipo": "fim", "titulo": "Fim", "posicao": _pos(5)},
    ],
    "transicoes": [
        ["inicio_cx", "e_troca"],
        ["inicio_loja", "e_troca"],
        ["aprovar", "gerar_vale"],
        ["gerar_vale", "fim"],
    ],
}  # fmt: skip
