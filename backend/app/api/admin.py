"""Área de Administração: só desenvolvedores (grupo BPM_GRUPO_DEV).

A permissão é checada aqui na API; esconder o botão na tela é só conveniência.
Toda rota nova de administração entra neste router e herda a proteção.
"""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr

from app.api.deps import (
    LogAcessosDep,
    RepoFuncoesDep,
    RepoUsuariosDep,
    SettingsDep,
    UsuarioLogado,
    usuario_dev,
)
from app.api.processos import LojasDep, RepoDep
from app.construtor.definicao import Processo
from app.infra.funcoes import Funcao, FuncaoNaoEncontrada, RegraFuncaoViolada
from app.infra.lojas import LojaNaoEncontrada, RegraLojaViolada
from app.infra.lojas import RepositorioLojasMemoria as RepoLojas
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
        descricao="Quem usa o sistema, o acesso de cada um e as funções.",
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
PerfilTela = Literal["usuario", "admin"]


class UsuarioAdmin(BaseModel):
    id: int
    login: str
    nome: str
    email: str | None
    perfil: str  # efetivo: admin pelo grupo do AD conta como admin
    perfil_marcado: str  # o que foi escolhido na tela
    admin_pelo_grupo: bool
    marcas: list[str]  # subfunção: marcas inteiras
    lojas: list[str]  # subfunção: lojas avulsas
    total_lojas: int  # lojas a que a pessoa tem acesso (marcas + avulsas)
    funcoes: list[str] = []  # ids das funções de que a pessoa faz parte
    cadastrado_por: str | None
    criado_em: datetime
    ultimo_login_em: datetime | None


class NovoUsuario(BaseModel):
    email: EmailStr
    perfil: PerfilTela = "usuario"
    funcoes: list[str] = []
    marcas: list[str] = []
    lojas: list[str] = []


class MudancaPerfil(BaseModel):
    perfil: PerfilTela


class Subfuncao(BaseModel):
    marcas: list[str] = []
    lojas: list[str] = []


class FuncoesDaPessoa(BaseModel):
    funcoes: list[str] = []


class AcessoSaida(BaseModel):
    em: datetime
    login: str
    nome: str
    resultado: str
    origem: str
    ip: str | None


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
    origem: str = "sistema"  # "sistema" (procedure) ou "bpm" (cadastrada na tela)
    criada_por: str | None = None


class NovaLoja(BaseModel):
    nome: str
    marca: str


def _todas_lojas(lojas: RepoLojas) -> list[Loja]:
    return [
        Loja(id=x.id, nome=x.nome, marca=x.marca, origem=x.origem, criada_por=x.criada_por)
        for x in lojas.listar()
    ]


def lojas_do_gerente(
    marcas: tuple[str, ...], lojas: tuple[str, ...], catalogo: RepoLojas
) -> list[str]:
    """Lojas da subfunção: todas as das marcas (inclusive as que abrirem depois) + as avulsas."""
    return sorted({x.id for x in _todas_lojas(catalogo) if x.marca in marcas} | set(lojas))


def _conferir(
    marcas: list[str], lojas: list[str], catalogo: RepoLojas
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    todas = _todas_lojas(catalogo)
    if set(marcas) - {x.marca for x in todas}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Marca inexistente.")
    if set(lojas) - {x.id for x in todas}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Loja inexistente.")
    # loja avulsa de uma marca que já está inteira é redundante
    marcas_lojas = {x.id: x.marca for x in todas}
    return tuple(marcas), tuple(x for x in lojas if marcas_lojas[x] not in marcas)


def _saida(r: RegistroUsuario, grupo_dev: str, catalogo: RepoLojas) -> UsuarioAdmin:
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
def lojas(catalogo: LojasDep) -> list[Loja]:
    return _todas_lojas(catalogo)


@router.post("/lojas", status_code=status.HTTP_201_CREATED)
def criar_loja(dados: NovaLoja, eu: DevDep, catalogo: LojasDep) -> Loja:
    try:
        x = catalogo.criar(dados.nome, dados.marca, por=eu.login)
    except RegraLojaViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return Loja(id=x.id, nome=x.nome, marca=x.marca, origem=x.origem, criada_por=x.criada_por)


@router.delete("/lojas/{codigo}", status_code=status.HTTP_204_NO_CONTENT)
def apagar_loja(codigo: str, catalogo: LojasDep, repo: RepoUsuariosDep) -> None:
    quem = [u.nome for u in repo.listar() if codigo in u.lojas]
    if quem:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Esta loja está na subfunção de " + ", ".join(quem) + ". Tire dela antes de apagar.",
        )
    try:
        catalogo.remover(codigo)
    except LojaNaoEncontrada as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Loja não encontrada") from erro
    except RegraLojaViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro


@router.get("/usuarios")
def listar_usuarios(
    repo: RepoUsuariosDep, settings: SettingsDep, catalogo: LojasDep, funcoes: RepoFuncoesDep
) -> list[UsuarioAdmin]:
    todas = funcoes.listar()
    return [
        _saida(r, settings.grupo_dev, catalogo).model_copy(
            update={"funcoes": [f.id for f in todas if r.login in f.membros]}
        )
        for r in repo.listar()
    ]


def _com_funcoes(saida: UsuarioAdmin, funcoes: RepoFuncoesDep) -> UsuarioAdmin:
    ids = [f.id for f in funcoes.listar() if saida.login in f.membros]
    return saida.model_copy(update={"funcoes": ids})


def _conferir_funcoes(ids: list[str], funcoes: RepoFuncoesDep) -> tuple[str, ...]:
    if any(funcoes.obter(f) is None for f in ids):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Função inexistente.")
    return tuple(ids)


@router.post("/usuarios", status_code=status.HTTP_201_CREATED)
def cadastrar_usuario(
    dados: NovoUsuario,
    eu: DevDep,
    repo: RepoUsuariosDep,
    settings: SettingsDep,
    catalogo: LojasDep,
    funcoes: RepoFuncoesDep,
) -> UsuarioAdmin:
    ids = _conferir_funcoes(dados.funcoes, funcoes)
    try:
        marcas, lojas_ = _conferir(dados.marcas, dados.lojas, catalogo)
        r = repo.cadastrar(str(dados.email), dados.perfil, marcas, lojas_, por=eu.login)
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    funcoes.definir_da_pessoa(r.login, ids)
    return _com_funcoes(_saida(r, settings.grupo_dev, catalogo), funcoes)


@router.patch("/usuarios/{usuario_id}")
def mudar_perfil(
    usuario_id: int,
    dados: MudancaPerfil,
    eu: DevDep,
    repo: RepoUsuariosDep,
    settings: SettingsDep,
    catalogo: LojasDep,
    funcoes: RepoFuncoesDep,
) -> UsuarioAdmin:
    try:
        r = repo.definir_perfil(
            usuario_id, dados.perfil, por=eu.login, grupo_dev=settings.grupo_dev
        )
    except UsuarioNaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado") from erro
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _com_funcoes(_saida(r, settings.grupo_dev, catalogo), funcoes)


@router.put("/usuarios/{usuario_id}/subfuncao")
def mudar_subfuncao(
    usuario_id: int,
    dados: Subfuncao,
    eu: DevDep,
    repo: RepoUsuariosDep,
    settings: SettingsDep,
    catalogo: LojasDep,
    funcoes: RepoFuncoesDep,
) -> UsuarioAdmin:
    marcas, lojas_ = _conferir(dados.marcas, dados.lojas, catalogo)
    try:
        r = repo.definir_subfuncao(usuario_id, marcas, lojas_, por=eu.login)
    except UsuarioNaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado") from erro
    return _com_funcoes(_saida(r, settings.grupo_dev, catalogo), funcoes)


@router.put("/usuarios/{usuario_id}/funcoes")
def mudar_funcoes(
    usuario_id: int,
    dados: FuncoesDaPessoa,
    repo: RepoUsuariosDep,
    settings: SettingsDep,
    catalogo: LojasDep,
    funcoes: RepoFuncoesDep,
) -> UsuarioAdmin:
    r = next((u for u in repo.listar() if u.id == usuario_id), None)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado")
    funcoes.definir_da_pessoa(r.login, _conferir_funcoes(dados.funcoes, funcoes))
    return _com_funcoes(_saida(r, settings.grupo_dev, catalogo), funcoes)


@router.delete("/usuarios/{usuario_id}", status_code=status.HTTP_204_NO_CONTENT)
def remover_usuario(
    usuario_id: int,
    eu: DevDep,
    repo: RepoUsuariosDep,
    funcoes: RepoFuncoesDep,
    settings: SettingsDep,
) -> None:
    try:
        r = repo.remover(usuario_id, por=eu.login, grupo_dev=settings.grupo_dev)
    except UsuarioNaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuário não encontrado") from erro
    except RegraUsuarioViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    funcoes.tirar_pessoa(r.login)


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


@router.get("/acessos")
def log_de_acessos(log: LogAcessosDep) -> list[AcessoSaida]:
    return [
        AcessoSaida(
            em=a.em, login=a.login, nome=a.nome, resultado=a.resultado, origem=a.origem, ip=a.ip
        )
        for a in log.listar()
    ]


# ---------- Funções ----------


class FuncaoSaida(BaseModel):
    id: str
    nome: str
    membros: list[str]
    criada_por: str | None
    criada_em: datetime


class FuncaoEntrada(BaseModel):
    nome: str
    membros: list[str] = []


def _funcao(f: Funcao) -> FuncaoSaida:
    return FuncaoSaida(
        id=f.id,
        nome=f.nome,
        membros=list(f.membros),
        criada_por=f.criada_por,
        criada_em=f.criada_em,
    )


def _membros_validos(membros: list[str], usuarios: RepoUsuariosDep) -> tuple[str, ...]:
    logins = {u.login for u in usuarios.listar()}
    if set(membros) - logins:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Pessoa não cadastrada.")
    return tuple(membros)


@router.get("/funcoes")
def listar_funcoes(funcoes: RepoFuncoesDep) -> list[FuncaoSaida]:
    return [_funcao(f) for f in funcoes.listar()]


@router.post("/funcoes", status_code=status.HTTP_201_CREATED)
def criar_funcao(
    dados: FuncaoEntrada, eu: DevDep, funcoes: RepoFuncoesDep, usuarios: RepoUsuariosDep
) -> FuncaoSaida:
    try:
        f = funcoes.criar(dados.nome, _membros_validos(dados.membros, usuarios), por=eu.login)
    except RegraFuncaoViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _funcao(f)


@router.put("/funcoes/{funcao_id}")
def alterar_funcao(
    funcao_id: str, dados: FuncaoEntrada, funcoes: RepoFuncoesDep, usuarios: RepoUsuariosDep
) -> FuncaoSaida:
    try:
        f = funcoes.atualizar(funcao_id, dados.nome, _membros_validos(dados.membros, usuarios))
    except FuncaoNaoEncontrada as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Função não encontrada") from erro
    except RegraFuncaoViolada as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    return _funcao(f)


def _usa_funcao(p: Processo, funcao_id: str) -> bool:
    resps = [e.responsavel for e in p.etapas] + [r.responsavel for r in p.raias]
    return any(r is not None and r.funcao == funcao_id for r in resps)


@router.delete("/funcoes/{funcao_id}", status_code=status.HTTP_204_NO_CONTENT)
def apagar_funcao(funcao_id: str, funcoes: RepoFuncoesDep, processos: RepoDep) -> None:
    usada_em = sorted(
        codigo
        for codigo in processos.codigos()
        if any(
            p is not None and _usa_funcao(p, funcao_id)
            for p in (processos.obter(codigo), processos.rascunho(codigo))
        )
    )
    if usada_em:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Esta função está em uso no(s) processo(s) " + ", ".join(usada_em) + ".",
        )
    try:
        funcoes.remover(funcao_id)
    except FuncaoNaoEncontrada as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Função não encontrada") from erro
