"""Usuários e funções: as mesmas regras na memória (protótipo) e no banco (schema bpm_lite).

O banco aqui é um SQLite em memória com o schema anexado, para rodar sem servidor (também na
CI). Com BPM_TESTE_BANCO_URL (um PostgreSQL, ex.: o local), rodam lá também, num schema
`bpm_lite_teste` criado e apagado pelo teste (o `bpm_lite` não é tocado).
"""

import os
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infra import modelos
from app.infra.db import SCHEMA, Base
from app.infra.funcoes import (
    Funcao,
    FuncaoNaoEncontrada,
    RegraFuncaoViolada,
    RepositorioFuncoes,
    RepositorioFuncoesMemoria,
    RepositorioFuncoesSql,
)
from app.infra.usuarios import (
    AcessoRemovido,
    Perfil,
    PerfilExterno,
    RegraUsuarioViolada,
    RepositorioUsuarios,
    RepositorioUsuariosMemoria,
    RepositorioUsuariosSql,
    UsuarioNaoEncontrado,
)

_ = modelos
DEV = "BPM-DEV"
Repos = tuple[RepositorioUsuarios, RepositorioFuncoes]


def _sqlite() -> Engine:
    engine = create_engine("sqlite://", poolclass=StaticPool)

    @event.listens_for(engine, "connect")
    def _anexar(conexao: Any, _registro: Any) -> None:
        conexao.execute(f"ATTACH DATABASE ':memory:' AS {SCHEMA}")

    return engine


def _bancos() -> list[str]:
    return ["sqlite"] + (["externo"] if os.environ.get("BPM_TESTE_BANCO_URL") else [])


@pytest.fixture(params=["memoria", *_bancos()])
def repos(
    request: pytest.FixtureRequest,
) -> Iterator[tuple[RepositorioUsuarios, RepositorioFuncoes]]:
    if request.param == "memoria":
        yield RepositorioUsuariosMemoria(), RepositorioFuncoesMemoria()
        return
    if request.param == "sqlite":
        engine = _sqlite()
        Base.metadata.create_all(engine)
        sessoes = sessionmaker(bind=engine, expire_on_commit=False)
        yield RepositorioUsuariosSql(sessoes), RepositorioFuncoesSql(sessoes)
        return
    # banco de verdade: num schema só de teste, apagado no fim (nunca o bpm_lite)
    engine = create_engine(os.environ["BPM_TESTE_BANCO_URL"]).execution_options(
        schema_translate_map={SCHEMA: f"{SCHEMA}_teste"}
    )
    with engine.begin() as c:
        c.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}_teste"'))
    Base.metadata.create_all(engine)
    sessoes = sessionmaker(bind=engine, expire_on_commit=False)
    yield RepositorioUsuariosSql(sessoes), RepositorioFuncoesSql(sessoes)
    with engine.begin() as c:
        c.execute(text(f'DROP SCHEMA "{SCHEMA}_teste" CASCADE'))


@pytest.fixture
def usuarios(repos: Repos) -> RepositorioUsuarios:
    return repos[0]


@pytest.fixture
def funcoes(repos: Repos) -> RepositorioFuncoes:
    return repos[1]


def _entrar(repo: RepositorioUsuarios, login: str, grupos: tuple[str, ...] = ()) -> int:
    return repo.sincronizar(PerfilExterno(login, login.title(), f"{login}@ex.com", grupos)).id


# ---------- Usuários ----------


def test_login_cria_e_atualiza(usuarios: RepositorioUsuarios) -> None:
    uid = _entrar(usuarios, "ana", (DEV,))
    r = usuarios.sincronizar(PerfilExterno("ana", "Ana R", "ana@ex.com", ()))
    assert r.id == uid and r.grupos == () and r.ultimo_login_em is not None
    assert r.criado_em.tzinfo is not None
    assert [u.login for u in usuarios.listar()] == ["ana"]


def test_cadastro_pelo_email_ganha_nome_no_login(usuarios: RepositorioUsuarios) -> None:
    usuarios.cadastrar(" Bia@Ex.com ", Perfil.USUARIO, ("SHO",), ("L1",), "admin")
    r = usuarios.sincronizar(PerfilExterno("bia", "Bia Lima", "bia@ex.com", ()))
    assert (r.login, r.nome, r.marcas, r.lojas) == ("bia@ex.com", "Bia Lima", ("SHO",), ("L1",))
    with pytest.raises(RegraUsuarioViolada, match="já está cadastrado"):
        usuarios.cadastrar("bia@ex.com", Perfil.USUARIO, (), (), "admin")


def test_regras_de_admin(usuarios: RepositorioUsuarios) -> None:
    ana = _entrar(usuarios, "ana")
    bia = _entrar(usuarios, "bia")
    usuarios.definir_perfil(ana, Perfil.ADMIN, "x", DEV)
    with pytest.raises(RegraUsuarioViolada, match="próprio"):
        usuarios.definir_perfil(ana, Perfil.USUARIO, "ana", DEV)
    with pytest.raises(RegraUsuarioViolada, match="pelo menos um admin"):
        usuarios.definir_perfil(ana, Perfil.USUARIO, "bia", DEV)
    with pytest.raises(RegraUsuarioViolada, match="pelo menos um admin"):
        usuarios.remover(ana, "bia", DEV)
    with pytest.raises(RegraUsuarioViolada, match="Acesso inválido"):
        usuarios.definir_perfil(bia, "chefe", "ana", DEV)
    ad = _entrar(usuarios, "caio", (DEV,))
    with pytest.raises(RegraUsuarioViolada, match="AD"):
        usuarios.remover(ad, "ana", DEV)


def test_remover_barra_o_login_e_recadastrar_devolve(usuarios: RepositorioUsuarios) -> None:
    bia = _entrar(usuarios, "bia")
    usuarios.remover(bia, "ana", DEV)
    assert usuarios.listar() == []
    with pytest.raises(AcessoRemovido):
        _entrar(usuarios, "bia")
    with pytest.raises(UsuarioNaoEncontrado):
        usuarios.definir_subfuncao(bia, (), (), "ana")
    volta = usuarios.cadastrar("bia@ex.com", Perfil.USUARIO, (), (), "ana")
    assert volta.id == bia and volta.ativo


def test_apagar_e_historico(usuarios: RepositorioUsuarios) -> None:
    bia = _entrar(usuarios, "bia")
    usuarios.definir_subfuncao(bia, ("HAI",), (), "ana")
    usuarios.definir_subfuncao(bia, ("HAI",), (), "ana")  # igual: não registra de novo
    usuarios.apagar(bia, "ana", DEV)
    assert usuarios.listar() == []
    assert [(e.acao, e.alvo) for e in usuarios.historico()] == [
        ("apagou", "bia"),
        ("mudou_subfuncao", "bia"),
    ]
    assert usuarios.historico()[1].marcas == ("HAI",)
    assert usuarios.sincronizar(PerfilExterno("bia", "Bia", None, ())).ativo  # entra como nova


# ---------- Funções ----------


def test_funcoes_criar_editar_apagar(funcoes: RepositorioFuncoes) -> None:
    f = funcoes.criar("  Gerência   Comercial ", ("bia", "ana", "bia"), "admin", tem_subfuncao=True)
    assert (f.id, f.nome, f.membros, f.tem_subfuncao) == (
        "gerencia_comercial",
        "Gerência Comercial",
        ("ana", "bia"),
        True,
    )
    assert funcoes.criar("Gerência-Comercial!", (), "admin").id == "gerencia_comercial_2"
    with pytest.raises(RegraFuncaoViolada, match="Já existe"):
        funcoes.criar("gerência comercial", (), "admin")
    with pytest.raises(RegraFuncaoViolada, match="2 a 60"):
        funcoes.criar("X", (), "admin")
    f = funcoes.atualizar("gerencia_comercial", "Gerência Comercial", ("bia", "caio"))
    assert f.membros == ("bia", "caio") and f.tem_subfuncao is True
    assert funcoes.membros("gerencia_comercial") == ("bia", "caio")
    assert [x.nome for x in funcoes.listar()] == ["Gerência Comercial", "Gerência-Comercial!"]
    funcoes.remover("gerencia_comercial_2")
    assert funcoes.obter("gerencia_comercial_2") is None
    with pytest.raises(FuncaoNaoEncontrada):
        funcoes.remover("gerencia_comercial_2")
    with pytest.raises(FuncaoNaoEncontrada):
        funcoes.atualizar("nao_existe", "Nome", ())


def test_funcoes_da_pessoa(funcoes: RepositorioFuncoes) -> None:
    for nome in ("RH", "TI", "Lojas"):
        funcoes.criar(nome, ("ana",), "admin")
    funcoes.definir_da_pessoa("bia", ("rh", "ti"))
    funcoes.definir_da_pessoa("ana", ("lojas",))
    assert {f.id: f.membros for f in funcoes.listar()} == {
        "lojas": ("ana",),
        "rh": ("bia",),
        "ti": ("bia",),
    }
    with pytest.raises(FuncaoNaoEncontrada):
        funcoes.definir_da_pessoa("bia", ("nao_existe",))
    funcoes.tirar_pessoa("bia")
    assert funcoes.membros("rh") == () and funcoes.membros("lojas") == ("ana",)


def test_exemplos_entram_uma_vez(repos: Repos) -> None:
    usuarios, funcoes = repos
    exemplo = Funcao(id="rh", nome="RH", membros=("ana",))
    funcoes.incluir_exemplo(exemplo)
    funcoes.incluir_exemplo(Funcao(id="rh", nome="Outro", membros=()))
    assert [(f.nome, f.membros) for f in funcoes.listar()] == [("RH", ("ana",))]
    _entrar(usuarios, "ana")
    assert len(usuarios.listar()) == 1


def test_exemplo_nao_volta_quem_foi_removido() -> None:
    from app.infra.usuarios import RegistroUsuario

    repo = RepositorioUsuariosMemoria()
    ana = _entrar(repo, "ana")
    repo.remover(ana, "x", DEV)
    repo.incluir_exemplo(RegistroUsuario(id=0, login="ana", nome="Ana", email=None))
    assert repo.listar() == []
