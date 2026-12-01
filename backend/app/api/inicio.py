"""Tela Início: processos que a pessoa pode abrir, tarefas e solicitações.

Na Fase 1 ainda não há processos, tarefas nem pedidos: as listas vêm vazias.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.deps import UsuarioDep

router = APIRouter(prefix="/api", tags=["início"])


class ProcessoResumo(BaseModel):
    codigo: str
    nome: str
    area: str
    descricao: str | None = None


class TarefaResumo(BaseModel):
    id: int
    titulo: str
    processo: str
    protocolo: str
    prazo: str | None


class SolicitacaoResumo(BaseModel):
    protocolo: str
    titulo: str
    situacao: str
    etapas_total: int
    etapas_concluidas: int


class Inicio(BaseModel):
    mais_usados: list[ProcessoResumo]
    tarefas: list[TarefaResumo]
    solicitacoes: list[SolicitacaoResumo]


@router.get("/inicio")
def inicio(usuario: UsuarioDep) -> Inicio:
    return Inicio(mais_usados=[], tarefas=[], solicitacoes=[])


@router.get("/processos/busca")
def buscar_processos(q: str, usuario: UsuarioDep) -> list[ProcessoResumo]:
    return []
