"""Esquema dos formulários: passos, campos, listas por procedure e preenchimento automático."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class Modelo(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class TipoCampo(StrEnum):
    TEXTO = "texto"
    TEXTO_LONGO = "texto_longo"
    NUMERO = "numero"
    DATA = "data"
    ESCOLHA_UNICA = "escolha_unica"
    ESCOLHA_MULTIPLA = "escolha_multipla"
    LISTA = "lista"  # opções vindas de uma procedure de lista
    ANEXO = "anexo"
    TABELA = "tabela"
    INFORMATIVO = "informativo"
    # botão que chama uma procedure de consulta e preenche outros campos com a resposta
    # (no sistema antigo: componente "Função Externa", ex.: Validar CPF/CNPJ)
    CONSULTA = "consulta"


class Opcao(Modelo):
    valor: str
    rotulo: str


class FonteLista(Modelo):
    """Procedure de um campo do tipo lista ou consulta."""

    procedure: str
    # parâmetro da procedure -> id do campo cujo valor é enviado
    parametros: dict[str, str] = {}
    # coluna devolvida pela procedure -> id do campo que ela preenche sozinha
    preenche: dict[str, str] = {}


class ValorCondicional(Modelo):
    """Regra de valor automático: quando `se` for verdadeira, o componente recebe `valor`."""

    se: dict[str, Any]
    valor: Any


class Campo(Modelo):
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,59}$")
    tipo: TipoCampo
    rotulo: str
    ajuda: str | None = None
    obrigatorio: bool = False
    somente_leitura: bool = False
    # valor padrão; "$solicitante.nome", "$solicitante.login" e "$hoje" vêm do sistema
    padrao: Any = None
    opcoes: list[Opcao] = []
    lista: FonteLista | None = None
    mostrar_quando: dict[str, Any] | None = None
    # valor que depende de outra resposta (ex.: Cor = verde -> 120 reais); vale a primeira que bater
    valores_por_condicao: list[ValorCondicional] = []
    # largura na tela larga: 1 = 1/3, 4 = 1/2, 2 = 2/3, 3 = inteira
    # (o 4 veio depois, por isso fora de ordem)
    largura: int = Field(default=1, ge=1, le=4)
    texto: str | None = None  # conteúdo do campo informativo
    colunas: list["Campo"] = []  # campo do tipo tabela: colunas de cada linha


class Secao(Modelo):
    titulo: str | None = None
    campos: list[Campo]


class Passo(Modelo):
    titulo: str
    secoes: list[Secao]

    def campos(self) -> list[Campo]:
        return [c for s in self.secoes for c in s.campos]


class Formulario(Modelo):
    passos: list[Passo]

    def campos(self) -> list[Campo]:
        return [c for p in self.passos for c in p.campos()]
