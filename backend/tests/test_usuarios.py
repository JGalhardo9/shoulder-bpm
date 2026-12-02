import pytest
from fastapi.testclient import TestClient

from app.infra.usuarios import (
    AcessoRemovido,
    PerfilExterno,
    RegistroUsuario,
    RegraUsuarioViolada,
    RepositorioUsuariosMemoria,
)

DEV = "BPM-DEV"


def _perfil(login: str, grupos: tuple[str, ...] = ()) -> PerfilExterno:
    return PerfilExterno(login=login, nome=login.title(), email=None, grupos=grupos)


def _admin(i: int, login: str) -> RegistroUsuario:
    return RegistroUsuario(i, login, login.title(), None, perfil="admin")


# ---------- Regras (repositório) ----------


def test_cadastro_por_email_e_primeiro_login_herda_perfil() -> None:
    repo = RepositorioUsuariosMemoria()
    repo.cadastrar("Maria.Souza@Empresa.com", "gerente", (), ("102", "101"), por="admin")
    r = repo.sincronizar(_perfil("maria.souza@empresa.com"))
    assert r.perfil == "gerente"
    assert r.lojas == ("101", "102")
    assert not r.eh_admin(DEV)
    assert len(repo.listar()) == 1


def test_gerente_precisa_de_loja_e_so_gerente_tem_loja() -> None:
    repo = RepositorioUsuariosMemoria()
    with pytest.raises(RegraUsuarioViolada, match="pelo menos uma marca ou loja"):
        repo.cadastrar("a@x.com", "gerente", (), (), por="admin")
    r = repo.cadastrar("b@x.com", "usuario", (), ("101",), por="admin")
    assert r.lojas == ()


def test_cadastro_duplicado_e_perfil_invalido() -> None:
    repo = RepositorioUsuariosMemoria()
    repo.cadastrar("a@x.com", "usuario", (), (), por="admin")
    with pytest.raises(RegraUsuarioViolada, match="já está cadastrado"):
        repo.cadastrar("A@X.com", "usuario", (), (), por="admin")
    with pytest.raises(RegraUsuarioViolada, match="Função inválida"):
        repo.cadastrar("c@x.com", "diretor", (), (), por="admin")


def test_ninguem_tira_o_proprio_admin() -> None:
    repo = RepositorioUsuariosMemoria([_admin(1, "ana"), _admin(2, "bia")])
    with pytest.raises(RegraUsuarioViolada, match="próprio"):
        repo.definir_perfil(1, "gerente", (), ("101",), por="ana", grupo_dev=DEV)


def test_ultimo_admin_nao_sai() -> None:
    repo = RepositorioUsuariosMemoria([_admin(1, "ana"), RegistroUsuario(2, "bia", "Bia", None)])
    with pytest.raises(RegraUsuarioViolada, match="pelo menos um admin"):
        repo.definir_perfil(1, "usuario", (), (), por="bia", grupo_dev=DEV)


def test_admin_pelo_grupo_conta_e_nao_e_tirado_pela_tela() -> None:
    repo = RepositorioUsuariosMemoria([_admin(1, "ana"), RegistroUsuario(2, "bia", "Bia", None)])
    repo.sincronizar(_perfil("bia", (DEV,)))
    repo.definir_perfil(1, "usuario", (), (), por="bia", grupo_dev=DEV)  # bia segue admin pelo AD
    with pytest.raises(RegraUsuarioViolada, match="grupo"):
        repo.definir_perfil(2, "gerente", (), ("101",), por="ana", grupo_dev=DEV)


def test_historico_registra_quem_fez() -> None:
    repo = RepositorioUsuariosMemoria([_admin(1, "ana")])
    repo.cadastrar("bia@x.com", "usuario", (), (), por="ana")
    repo.definir_perfil(2, "gerente", (), ("101",), por="ana", grupo_dev=DEV)
    eventos = [(e.por, e.alvo, e.acao, e.perfil, e.lojas) for e in repo.historico()]
    assert eventos == [
        ("ana", "bia@x.com", "mudou_perfil", "gerente", ("101",)),
        ("ana", "bia@x.com", "cadastrou", "usuario", ()),
    ]


# ---------- API ----------


def _entrar(c: TestClient, login: str) -> None:
    assert c.post("/auth/dev-login", json={"login": login}).status_code == 200


def test_api_usuarios_so_para_admin(cliente: TestClient) -> None:
    _entrar(cliente, "loja")
    assert cliente.get("/api/admin/usuarios").status_code == 403
    assert cliente.post("/api/admin/usuarios", json={"email": "x@x.com"}).status_code == 403


def test_api_fluxo_completo(cliente: TestClient) -> None:
    _entrar(cliente, "admin")
    lojas = {x["id"]: x["nome"] for x in cliente.get("/api/admin/lojas").json()}
    assert lojas["101"] == "SHOULDER CENTRO" and "900" not in lojas

    r = cliente.post(
        "/api/admin/usuarios",
        json={"email": "ger@empresa.com", "perfil": "gerente", "lojas": ["101"]},
    )
    assert r.status_code == 201
    novo = r.json()
    assert (novo["perfil"], novo["lojas"], novo["cadastrado_por"]) == ("gerente", ["101"], "admin")

    admin = next(u for u in cliente.get("/api/admin/usuarios").json() if u["login"] == "admin")
    assert admin["perfil"] == "admin" and admin["admin_pelo_grupo"]

    # o gerente entra com o perfil e as lojas na sessão, mas não é admin
    _entrar(cliente, "ger@empresa.com")
    me = cliente.get("/api/me").json()
    assert (me["perfil"], me["lojas"], me["eh_dev"]) == ("gerente", ["101"], False)
    assert cliente.get("/api/admin/usuarios").status_code == 403

    _entrar(cliente, "admin")
    r = cliente.patch(f"/api/admin/usuarios/{novo['id']}", json={"perfil": "admin"})
    assert r.json()["perfil"] == "admin" and r.json()["lojas"] == []
    _entrar(cliente, "ger@empresa.com")
    r = cliente.patch(f"/api/admin/usuarios/{novo['id']}", json={"perfil": "usuario"})
    assert r.status_code == 409  # não pode tirar o próprio admin
    assert len(cliente.get("/api/admin/usuarios/historico").json()) == 2


def test_api_validacoes(cliente: TestClient) -> None:
    _entrar(cliente, "admin")
    url = "/api/admin/usuarios"
    assert cliente.post(url, json={"email": "nao-e-email"}).status_code == 422
    assert cliente.post(url, json={"email": "a@x.com", "perfil": "diretor"}).status_code == 422
    r = cliente.post(url, json={"email": "a@x.com", "perfil": "gerente", "lojas": ["999"]})
    assert r.status_code == 422  # loja inexistente
    r = cliente.post(url, json={"email": "a@x.com", "perfil": "gerente"})
    assert r.status_code == 409 and "loja" in r.json()["detail"]
    assert cliente.patch(f"{url}/999", json={"perfil": "admin"}).status_code == 404


def test_gerente_por_marca_cobre_todas_as_lojas_dela(cliente: TestClient) -> None:
    _entrar(cliente, "admin")
    lojas = cliente.get("/api/admin/lojas").json()
    assert {x["marca"] for x in lojas} == {"Shoulder", "Haight", "Oriba"}
    oriba = [x["id"] for x in lojas if x["marca"] == "Oriba"]
    r = cliente.post(
        "/api/admin/usuarios",
        json={
            "email": "regional@empresa.com",
            "perfil": "gerente",
            "marcas": ["Oriba"],
            "lojas": [oriba[0], "101"],  # a loja da Oriba é redundante e sai
        },
    )
    assert r.status_code == 201
    u = r.json()
    assert (u["marcas"], u["lojas"], u["total_lojas"]) == (["Oriba"], ["101"], len(oriba) + 1)
    r = cliente.post(
        "/api/admin/usuarios",
        json={"email": "x@empresa.com", "perfil": "gerente", "marcas": ["Zara"]},
    )
    assert r.status_code == 422


# ---------- Remover acesso ----------


def test_remover_acesso_bloqueia_login_e_volta_ao_cadastrar() -> None:
    repo = RepositorioUsuariosMemoria([_admin(1, "admin")])
    ana = repo.sincronizar(_perfil("ana"))
    with pytest.raises(RegraUsuarioViolada, match="próprio"):
        repo.remover(1, por="admin", grupo_dev=DEV)
    repo.remover(ana.id, por="admin", grupo_dev=DEV)
    assert [u.login for u in repo.listar()] == ["admin"]
    with pytest.raises(AcessoRemovido):
        repo.sincronizar(_perfil("ana"))
    repo.cadastrar("ana", "usuario", (), (), por="admin")  # cadastrar de novo devolve o acesso
    assert repo.sincronizar(_perfil("ana")).ativo
    assert [e.acao for e in repo.historico()][:2] == ["cadastrou", "removeu"]


def test_ultimo_admin_nao_e_removido() -> None:
    repo = RepositorioUsuariosMemoria([_admin(1, "admin"), _admin(2, "bia")])
    repo.remover(2, por="admin", grupo_dev=DEV)
    outro = RepositorioUsuariosMemoria([_admin(1, "admin")])
    outro.sincronizar(_perfil("dev", (DEV,)))  # admin pelo AD: não sai pela tela
    with pytest.raises(RegraUsuarioViolada, match="AD"):
        outro.remover(2, por="admin", grupo_dev=DEV)


def test_api_remover_usuario_e_funcoes(cliente: TestClient) -> None:
    _entrar(cliente, "admin")
    _entrar(cliente, "ana.ribeiro")
    _entrar(cliente, "admin")
    ana = next(u for u in cliente.get("/api/admin/usuarios").json() if u["login"] == "ana.ribeiro")

    r = cliente.post(
        "/api/admin/funcoes", json={"nome": "Gerência de Loja", "membros": ["ana.ribeiro"]}
    )
    assert r.status_code == 201 and r.json()["id"] == "gerencia_de_loja"
    assert cliente.post("/api/admin/funcoes", json={"nome": "gerência de loja"}).status_code == 409
    assert cliente.post(
        "/api/admin/funcoes", json={"nome": "X", "membros": ["ninguem"]}
    ).status_code in (409, 422)
    usuarios = {u["login"]: u for u in cliente.get("/api/admin/usuarios").json()}
    assert usuarios["ana.ribeiro"]["funcoes"] == ["gerencia_de_loja"]

    assert cliente.delete(f"/api/admin/usuarios/{ana['id']}").status_code == 204
    assert "ana.ribeiro" not in {u["login"] for u in cliente.get("/api/admin/usuarios").json()}
    funcao = next(
        f for f in cliente.get("/api/admin/funcoes").json() if f["id"] == "gerencia_de_loja"
    )
    assert funcao["membros"] == []  # saiu das funções
    assert cliente.post("/auth/dev-login", json={"login": "ana.ribeiro"}).status_code == 403

    # função em uso num processo não é apagada; a que não está em uso, sim
    assert cliente.delete("/api/admin/funcoes/gerencia_comercial").status_code == 409
    assert cliente.delete("/api/admin/funcoes/gerencia_de_loja").status_code == 204
