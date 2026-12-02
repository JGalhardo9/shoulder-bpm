"""Definição de um processo publicado: dados de catálogo, formulário e etapas."""

from enum import StrEnum
from typing import Any

from pydantic import Field

from app.formularios.esquema import Formulario, Modelo


class TipoEtapa(StrEnum):
    INICIO = "inicio"
    APROVACAO = "aprovacao"
    TAREFA = "tarefa"
    REGRA = "regra"
    AUTOMACAO = "automacao"
    AVISO = "aviso"
    FIM = "fim"


class Responsavel(Modelo):
    descricao: str  # como aparece para o usuário: "Supervisor da filial"
    procedure: str | None = None
    parametros: dict[str, str] = {}
    grupo: str | None = None


class Etapa(Modelo):
    id: str
    tipo: TipoEtapa
    titulo: str
    responsavel: Responsavel | None = None
    prazo_dias_uteis: int | None = Field(default=None, ge=0)
    procedure: str | None = None
    parametros: dict[str, str] = {}
    # etapa de regra: condição e para onde ir (ids de etapa)
    se: dict[str, Any] | None = None
    entao: str | None = None
    senao: str | None = None


class Processo(Modelo):
    codigo: str
    nome: str
    area: str
    descricao: str
    palavras_busca: list[str] = []
    versao: int = 1
    formulario: Formulario
    etapas: list[Etapa]
