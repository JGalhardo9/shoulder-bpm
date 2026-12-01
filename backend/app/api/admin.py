"""Área de Administração: só desenvolvedores (grupo BPM_GRUPO_DEV).

A permissão é checada aqui na API; esconder o botão na tela é só conveniência.
Toda rota nova de administração entra neste router e herda a proteção.
"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr

from app.api.deps import RepoUsuariosDep, SettingsDep, UsuarioLogado, usuario_dev
from app.infra.usuarios import RegistroUsuario, RegraUsuarioViolada, UsuarioNaoEncontrado

router = APIRouter(prefix="/api/admin", tags=["administração"], dependencies=[Depends(usuario_dev)])


class AreaAdmin(BaseModel):
    id: str
    titulo: str
    descricao: str
    fase: int
    disponivel: bool


AREAS = [
    AreaAdmin(
        id="usuarios",
        titulo="Usuários",
        descricao="Quem usa o sistema e quem tem acesso à Administração.",
        fase=1,
        disponivel=True,
    ),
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


# ---------- Usuários ----------

DevDep = Annotated[UsuarioLogado, Depends(usuario_dev)]


class UsuarioAdmin(BaseModel):
    id: int
    login: str
    nome: str
    email: str | None
    admin_marcado: bool
    admin_pelo_grupo: bool
    eh_admin: bool
    cadastrado_por: str | None
    criado_em: datetime
    ultimo_login_em: datetime | None


class NovoUsuario(BaseModel):
    email: EmailStr
    admin: bool = False


class MudancaAdmin(BaseModel):
    admin: bool


class EventoUsuarioSaida(BaseModel):
    em: datetime
    por: str
    alvo: str
    acao: str


def _saida(r: RegistroUsuario, grupo_dev: str) -> UsuarioAdmin:
    return UsuarioAdmin(
        id=r.id,
        login=r.login,
        nome=r.nome,
        email=r.email,
        admin_marcado=r.admin,
        admin_pelo_grupo=grupo_dev in r.grupos,
        eh_admin=r.eh_admin(grupo_dev),
        cadastrado_por=r.cadastrado_por,
        criado_em=r.criado_em,
        ultimo_login_em=r.ultimo_login_em,
    )


@router.get("/usuarios")
def listar_usuarios(repo: RepoUsuariosDep, settings: SettingsDep) -> list[UsuarioAdmin]:
    return [_saida(r, settings.grupo_dev) for r in repo.listar()]


@router.post("/usuarios", status_code=status.HTTP_201_CREATED)
def cadastrar_usuario(
    dados: NovoUsuario, eu: DevDep, repo: RepoUsuariosDep, settings: SettingsDep
) -> UsuarioAdmin:
    try:
        r = repo.cadastrar(str(dados.email), dados.admin, por=eu.login)
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _saida(r, settings.grupo_dev)


@router.patch("/usuarios/{usuario_id}")
def mudar_admin(
    usuario_id: int,
    dados: MudancaAdmin,
    eu: DevDep,
    repo: RepoUsuariosDep,
    settings: SettingsDep,
) -> UsuarioAdmin:
    try:
        r = repo.definir_admin(usuario_id, dados.admin, por=eu.login, grupo_dev=settings.grupo_dev)
    except UsuarioNaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado") from erro
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _saida(r, settings.grupo_dev)


@router.get("/usuarios/historico")
def historico_usuarios(repo: RepoUsuariosDep) -> list[EventoUsuarioSaida]:
    return [
        EventoUsuarioSaida(em=e.em, por=e.por, alvo=e.alvo, acao=e.acao) for e in repo.historico()
    ]
