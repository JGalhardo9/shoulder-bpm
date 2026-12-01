"""Dados de exemplo do protótipo (pessoas fictícias e o processo TIC.01)."""

from typing import Any

from app.construtor.definicao import Processo
from app.infra.usuarios import RegistroUsuario


def usuarios_exemplo() -> list[RegistroUsuario]:
    dominio = "exemplo.com.br"
    pessoas = [
        ("ana.ribeiro", "Ana Ribeiro"),  # gerente de loja
        ("bruno.costa", "Bruno Costa"),  # supervisor de filiais
        ("carla.souza", "Carla Souza"),  # RH
        ("diego.lima", "Diego Lima"),  # compras
    ]
    return [
        RegistroUsuario(id=i, login=login, nome=nome, email=f"{login}@{dominio}")
        for i, (login, nome) in enumerate(pessoas, start=1)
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
    "etapas": [
        {"id": "inicio", "tipo": "inicio", "titulo": "Solicitação enviada"},
        {
            "id": "aprovacao_supervisor",
            "tipo": "aprovacao",
            "titulo": "Aprovação do supervisor",
            "responsavel": {
                "descricao": "Supervisor da filial",
                "procedure": "TIC01_SUPERVISOR_DA_FILIAL",
                "parametros": {"@filial": "filial"},
            },
            "prazoDiasUteis": 1,
        },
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
        {"id": "fim", "tipo": "fim", "titulo": "Acessos liberados"},
    ],
}  # fmt: skip


def processos_exemplo() -> list[Processo]:
    return [Processo.model_validate(TIC01)]
