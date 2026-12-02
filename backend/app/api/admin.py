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
    marcas: list[str]  # marcas inteiras
    lojas: list[str]  # lojas avulsas
    total_lojas: int  # lojas que o gerente cobre (marcas + avulsas)
    cadastrado_por: str | None
    criado_em: datetime
    ultimo_login_em: datetime | None


class NovoUsuario(BaseModel):
    email: EmailStr
    perfil: PerfilTela = "usuario"
    marcas: list[str] = []
    lojas: list[str] = []


class MudancaPerfil(BaseModel):
    perfil: PerfilTela
    marcas: list[str] = []
    lojas: list[str] = []


class EventoUsuarioSaida(BaseModel):
    em: datetime
    por: str
    alvo: str
    acao: str
    perfil: str
    marcas: list[str]
    lojas: list[str]


class Loja(BaseModel):
    id: str
    nome: str
    marca: str


def _todas_lojas(catalogo: CatalogoSimulado) -> list[Loja]:
    return [
        Loja(id=str(f["id"]), nome=str(f["rotulo"]), marca=str(f["marca"]))
        for f in catalogo.listar("GER_LISTA_LOJAS", {})
    ]


def lojas_do_gerente(
    marcas: tuple[str, ...], lojas: tuple[str, ...], catalogo: CatalogoSimulado
) -> list[str]:
    """Lojas cobertas: todas as das marcas (inclusive as que abrirem depois) + as avulsas."""
    return sorted({x.id for x in _todas_lojas(catalogo) if x.marca in marcas} | set(lojas))


def _conferir(
    marcas: list[str], lojas: list[str], catalogo: CatalogoSimulado
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    todas = _todas_lojas(catalogo)
    if set(marcas) - {x.marca for x in todas}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Marca inexistente.")
    if set(lojas) - {x.id for x in todas}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Loja inexistente.")
    # loja avulsa de uma marca que já está inteira é redundante
    marcas_lojas = {x.id: x.marca for x in todas}
    return tuple(marcas), tuple(x for x in lojas if marcas_lojas[x] not in marcas)


def _saida(r: RegistroUsuario, grupo_dev: str, catalogo: CatalogoSimulado) -> UsuarioAdmin:
    return UsuarioAdmin(
        id=r.id,
        login=r.login,
        nome=r.nome,
        email=r.email,
        perfil=r.perfil_efetivo(grupo_dev),
        perfil_marcado=r.perfil,
        admin_pelo_grupo=grupo_dev in r.grupos,
        marcas=list(r.marcas),
        lojas=list(r.lojas),
        total_lojas=len(lojas_do_gerente(r.marcas, r.lojas, catalogo)),
        cadastrado_por=r.cadastrado_por,
        criado_em=r.criado_em,
        ultimo_login_em=r.ultimo_login_em,
    )


@router.get("/lojas")
def lojas(catalogo: CatalogoDep) -> list[Loja]:
    return _todas_lojas(catalogo)


@router.get("/usuarios")
def listar_usuarios(
    repo: RepoUsuariosDep, settings: SettingsDep, catalogo: CatalogoDep
) -> list[UsuarioAdmin]:
    return [_saida(r, settings.grupo_dev, catalogo) for r in repo.listar()]


@router.post("/usuarios", status_code=status.HTTP_201_CREATED)
def cadastrar_usuario(
    dados: NovoUsuario,
    eu: DevDep,
    repo: RepoUsuariosDep,
    settings: SettingsDep,
    catalogo: CatalogoDep,
) -> UsuarioAdmin:
    try:
        marcas, lojas_ = _conferir(dados.marcas, dados.lojas, catalogo)
        r = repo.cadastrar(str(dados.email), dados.perfil, marcas, lojas_, por=eu.login)
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _saida(r, settings.grupo_dev, catalogo)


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
        marcas, lojas_ = _conferir(dados.marcas, dados.lojas, catalogo)
        r = repo.definir_perfil(
            usuario_id, dados.perfil, marcas, lojas_, por=eu.login, grupo_dev=settings.grupo_dev
        )
    except UsuarioNaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado") from erro
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _saida(r, settings.grupo_dev, catalogo)


@router.get("/usuarios/historico")
def historico_usuarios(repo: RepoUsuariosDep) -> list[EventoUsuarioSaida]:
    return [
        EventoUsuarioSaida(
            em=e.em,
            por=e.por,
            alvo=e.alvo,
            acao=e.acao,
            perfil=e.perfil,
            marcas=list(e.marcas),
            lojas=list(e.lojas),
        )
        for e in repo.historico()
    ]
