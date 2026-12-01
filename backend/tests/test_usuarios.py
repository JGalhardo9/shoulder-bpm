import pytest
from fastapi.testclient import TestClient

from app.infra.usuarios import (
    PerfilExterno,
    RegistroUsuario,
    RegraUsuarioViolada,
    RepositorioUsuariosMemoria,
)

DEV = "BPM-DEV"


def _perfil(login: str, grupos: tuple[str, ...] = ()) -> PerfilExterno:
    return PerfilExterno(login=login, nome=login.title(), email=None, grupos=grupos)


# ---------- Regras (repositório) ----------


def test_cadastro_por_email_e_primeiro_login_herda_admin() -> None:
    repo = RepositorioUsuariosMemoria()
    repo.cadastrar("Maria.Souza@Empresa.com", admin=True, por="admin")
    r = repo.sincronizar(_perfil("maria.souza@empresa.com"))
    assert r.eh_admin(DEV)
    assert r.nome == "Maria.Souza@Empresa.Com"  # nome vem do login no 1º acesso
    assert len(repo.listar()) == 1


def test_cadastro_duplicado_recusado() -> None:
    repo = RepositorioUsuariosMemoria()
    repo.cadastrar("a@x.com", admin=False, por="admin")
    with pytest.raises(RegraUsuarioViolada, match="já está cadastrado"):
        repo.cadastrar("A@X.com", admin=False, por="admin")


def test_ninguem_tira_o_proprio_admin() -> None:
    repo = RepositorioUsuariosMemoria(
        [
            RegistroUsuario(1, "ana", "Ana", None, admin=True),
            RegistroUsuario(2, "bia", "Bia", None, admin=True),
        ]
    )
    with pytest.raises(RegraUsuarioViolada, match="próprio"):
        repo.definir_admin(1, False, por="ana", grupo_dev=DEV)


def test_ultimo_admin_nao_sai() -> None:
    repo = RepositorioUsuariosMemoria(
        [RegistroUsuario(1, "ana", "Ana", None, admin=True), RegistroUsuario(2, "bia", "Bia", None)]
    )
    with pytest.raises(RegraUsuarioViolada, match="pelo menos um admin"):
        repo.definir_admin(1, False, por="bia", grupo_dev=DEV)


def test_admin_pelo_grupo_conta_como_admin() -> None:
    repo = RepositorioUsuariosMemoria(
        [RegistroUsuario(1, "ana", "Ana", None, admin=True), RegistroUsuario(2, "bia", "Bia", None)]
    )
    repo.sincronizar(_perfil("bia", (DEV,)))
    repo.definir_admin(1, False, por="bia", grupo_dev=DEV)  # bia segue admin pelo grupo
    assert not repo.listar()[0].eh_admin(DEV)


def test_historico_registra_quem_fez() -> None:
    repo = RepositorioUsuariosMemoria([RegistroUsuario(1, "ana", "Ana", None, admin=True)])
    repo.cadastrar("bia@x.com", admin=False, por="ana")
    repo.definir_admin(2, True, por="ana", grupo_dev=DEV)
    acoes = [(e.por, e.alvo, e.acao) for e in repo.historico()]
    assert acoes == [("ana", "bia@x.com", "deu admin"), ("ana", "bia@x.com", "cadastrou")]


# ---------- API ----------


def _entrar(c: TestClient, login: str) -> None:
    assert c.post("/auth/dev-login", json={"login": login}).status_code == 200


def test_api_usuarios_so_para_dev(cliente: TestClient) -> None:
    _entrar(cliente, "loja")
    assert cliente.get("/api/admin/usuarios").status_code == 403
    assert cliente.post("/api/admin/usuarios", json={"email": "x@x.com"}).status_code == 403


def test_api_fluxo_completo(cliente: TestClient) -> None:
    _entrar(cliente, "admin")
    r = cliente.post("/api/admin/usuarios", json={"email": "nova@empresa.com", "admin": True})
    assert r.status_code == 201
    novo = r.json()
    assert novo["eh_admin"] and novo["cadastrado_por"] == "admin"

    lista = cliente.get("/api/admin/usuarios").json()
    assert {u["login"] for u in lista} == {"admin", "nova@empresa.com"}
    admin = next(u for u in lista if u["login"] == "admin")
    assert admin["admin_pelo_grupo"] and not admin["admin_marcado"]

    # o cadastrado entra e já é DEV
    _entrar(cliente, "nova@empresa.com")
    assert cliente.get("/api/me").json()["eh_dev"] is True
    r = cliente.patch(f"/api/admin/usuarios/{novo['id']}", json={"admin": False})
    assert r.status_code == 409  # não pode tirar o próprio

    _entrar(cliente, "admin")
    r = cliente.patch(f"/api/admin/usuarios/{novo['id']}", json={"admin": False})
    assert r.status_code == 200 and r.json()["eh_admin"] is False
    assert len(cliente.get("/api/admin/usuarios/historico").json()) == 2


def test_api_email_invalido_e_inexistente(cliente: TestClient) -> None:
    _entrar(cliente, "admin")
    assert cliente.post("/api/admin/usuarios", json={"email": "nao-e-email"}).status_code == 422
    assert cliente.patch("/api/admin/usuarios/999", json={"admin": True}).status_code == 404
