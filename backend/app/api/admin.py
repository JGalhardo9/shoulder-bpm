"""Área de Administração: só desenvolvedores (grupo BPM_GRUPO_DEV).

A permissão é checada aqui na API; esconder o botão na tela é só conveniência.
Toda rota nova de administração entra neste router e herda a proteção.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import usuario_dev

router = APIRouter(prefix="/api/admin", tags=["administração"], dependencies=[Depends(usuario_dev)])


class AreaAdmin(BaseModel):
    id: str
    titulo: str
    descricao: str
    fase: int
    disponivel: bool


AREAS = [
    AreaAdmin(
        id="construtor",
        titulo="Construtor de processos",
        descricao="Criar e publicar processos: etapas, formulários e regras.",
        fase=3,
        disponivel=False,
    ),
    AreaAdmin(
        id="catalogo",
        titulo="Fontes de dados",
        descricao="Procedures liberadas para listas, automações e responsáveis.",
        fase=2,
        disponivel=False,
    ),
    AreaAdmin(
        id="atencao",
        titulo="Fila de atenção",
        descricao="Automações com erro aguardando correção e reexecução.",
        fase=5,
        disponivel=False,
    ),
]


@router.get("/areas")
def areas() -> list[AreaAdmin]:
    return AREAS
