"""Área de Administração: só desenvolvedores (grupo BPM_GRUPO_DEV).

A permissão é checada aqui na API; esconder o botão na tela é só conveniência.
Toda rota nova de administração entra neste router e herda a proteção.
"""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr

from app.api.deps import RepoUsuariosDep, SettingsDep, UsuarioLogado, usuario_dev
from app.api.processos import CatalogoDep
from app.catalogo.simulado import CatalogoSimulado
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
        descricao="Quem é admin, gerente de loja ou usuário comum.",
        fase=1,
        disponivel=True,
    ),
    AreaAdmin(
        id="construtor",
        titulo="Construtor de processos",
        descricao="Criar e publicar processos: etapas, formulários e regras.",
        fase=3,
        disponivel=True,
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
PerfilTela = Literal["usuario", "gerente", "admin"]


class UsuarioAdmin(BaseModel):
    id: int
    login: str
    nome: str
    email: str | None
    perfil: str  # efetivo: admin pelo grupo do AD conta como admin
    perfil_marcado: str  # o que foi escolhido na tela
    admin_pelo_grupo: bool
    lojas: list[str]
    cadastrado_por: str | None
    criado_em: datetime
    ultimo_login_em: datetime | None


class NovoUsuario(BaseModel):
    email: EmailStr
    perfil: PerfilTela = "usuario"
    lojas: list[str] = []


class MudancaPerfil(BaseModel):
    perfil: PerfilTela
    lojas: list[str] = []


class EventoUsuarioSaida(BaseModel):
    em: datetime
    por: str
    alvo: str
    acao: str
    perfil: str
    lojas: list[str]


class Loja(BaseModel):
    id: str
    nome: str


def _lojas_validas(catalogo: CatalogoSimulado) -> dict[str, str]:
    return {str(f["id"]): str(f["rotulo"]) for f in catalogo.listar("CML01_LISTA_FILIAIS", {})}


def _conferir_lojas(lojas: list[str], catalogo: CatalogoSimulado) -> tuple[str, ...]:
    validas = _lojas_validas(catalogo)
    desconhecidas = [x for x in lojas if x not in validas]
    if desconhecidas:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Loja inexistente.")
    return tuple(lojas)


def _saida(r: RegistroUsuario, grupo_dev: str) -> UsuarioAdmin:
    return UsuarioAdmin(
        id=r.id,
        login=r.login,
        nome=r.nome,
        email=r.email,
        perfil=r.perfil_efetivo(grupo_dev),
        perfil_marcado=r.perfil,
        admin_pelo_grupo=grupo_dev in r.grupos,
        lojas=list(r.lojas),
        cadastrado_por=r.cadastrado_por,
        criado_em=r.criado_em,
        ultimo_login_em=r.ultimo_login_em,
    )


@router.get("/lojas")
def lojas(catalogo: CatalogoDep) -> list[Loja]:
    return [Loja(id=k, nome=v) for k, v in _lojas_validas(catalogo).items()]


@router.get("/usuarios")
def listar_usuarios(repo: RepoUsuariosDep, settings: SettingsDep) -> list[UsuarioAdmin]:
    return [_saida(r, settings.grupo_dev) for r in repo.listar()]


@router.post("/usuarios", status_code=status.HTTP_201_CREATED)
def cadastrar_usuario(
    dados: NovoUsuario,
    eu: DevDep,
    repo: RepoUsuariosDep,
    settings: SettingsDep,
    catalogo: CatalogoDep,
) -> UsuarioAdmin:
    try:
        r = repo.cadastrar(
            str(dados.email), dados.perfil, _conferir_lojas(dados.lojas, catalogo), por=eu.login
        )
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _saida(r, settings.grupo_dev)


@router.patch("/usuarios/{usuario_id}")
def mudar_perfil(
    usuario_id: int,
    dados: MudancaPerfil,
    eu: DevDep,
    repo: RepoUsuariosDep,
    settings: SettingsDep,
    catalogo: CatalogoDep,
) -> UsuarioAdmin:
    try:
        r = repo.definir_perfil(
            usuario_id,
            dados.perfil,
            _conferir_lojas(dados.lojas, catalogo),
            por=eu.login,
            grupo_dev=settings.grupo_dev,
        )
    except UsuarioNaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado") from erro
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _saida(r, settings.grupo_dev)


@router.get("/usuarios/historico")
def historico_usuarios(repo: RepoUsuariosDep) -> list[EventoUsuarioSaida]:
    return [
        EventoUsuarioSaida(
            em=e.em, por=e.por, alvo=e.alvo, acao=e.acao, perfil=e.perfil, lojas=list(e.lojas)
        )
        for e in repo.historico()
    ]
