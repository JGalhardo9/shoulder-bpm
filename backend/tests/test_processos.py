from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.processos import get_repo_processos
from app.infra.exemplos import processos_exemplo, usuarios_exemplo
from app.infra.processos_memoria import RepositorioProcessosMemoria
from app.infra.usuarios import RepositorioUsuariosMemoria
from tests.test_formularios import COMPLETO


@pytest.fixture
def repo() -> RepositorioUsuariosMemoria:  # substitui o do conftest: com pessoas de exemplo
    return RepositorioUsuariosMemoria(usuarios_exemplo())


@pytest.fixture
def c(cliente: TestClient) -> Iterator[TestClient]:
    procs = RepositorioProcessosMemoria(processos_exemplo())
    cliente.app.dependency_overrides[get_repo_processos] = lambda: procs  # type: ignore[attr-defined]
    cliente.post("/auth/dev-login", json={"login": "ana.ribeiro"})
    yield cliente


def test_lista_e_busca(c: TestClient) -> None:
    assert [p["codigo"] for p in c.get("/api/processos").json()] == ["TIC.01"]
    for termo in ["liberar acesso para funcionária nova", "tic01", "wi-fi", "LINX"]:
        assert [p["codigo"] for p in c.get("/api/processos", params={"q": termo}).json()] == [
            "TIC.01"
        ], termo
    assert c.get("/api/processos", params={"q": "uniforme"}).json() == []


def test_formulario_com_valores_do_sistema(c: TestClient) -> None:
    p = c.get("/api/processos/TIC.01").json()
    campos = {
        cp["id"]: cp
        for passo in p["formulario"]["passos"]
        for s in passo["secoes"]
        for cp in s["campos"]
    }
    assert campos["requisicao_nome"]["padrao"] == "ana.ribeiro"
    assert len(campos["requisicao_data"]["padrao"]) == 10
    assert c.get("/api/processos/XYZ").status_code == 404


def test_listas_dependem_do_campo_anterior(c: TestClient) -> None:
    url = "/api/processos/TIC.01/campos"
    filiais = c.get(f"{url}/filial/opcoes", params={"tipo_funcionario": "loja"}).json()
    assert "900" not in [f["valor"] for f in filiais]
    assert c.get(f"{url}/funcionario/opcoes").json() == []  # sem filial ainda
    func = c.get(f"{url}/funcionario/opcoes", params={"filial": "101"}).json()
    marina = next(f for f in func if f["valor"] == "200101")
    assert marina["extras"]["cargo"] == "GERENTE LOJA"
    assert c.get(f"{url}/desconto/opcoes").status_code == 400  # não é lista


def test_envio_recalcula_no_servidor(c: TestClient) -> None:
    adulterado = {**COMPLETO, "requisicao_nome": "outra.pessoa", "funcionario_cargo": "DIRETOR"}
    r = c.post("/api/processos/TIC.01/solicitacoes", json={"respostas": adulterado})
    assert r.status_code == 201, r.text
    criado = r.json()
    assert criado["responsavel"] == "Bruno Costa"
    assert criado["prazo_dias_uteis"] == 1
    assert criado["situacao"] == "Aguardando aprovação do supervisor"

    procs = c.app.dependency_overrides[get_repo_processos]()  # type: ignore[attr-defined]
    dados = procs.solicitacoes_de("ana.ribeiro")[0].dados
    assert dados["requisicao_nome"] == "ana.ribeiro"  # não aceitou o valor enviado
    assert dados["funcionario_cargo"] == "GERENTE LOJA"  # veio da lista, não do navegador

    minhas = c.get("/api/solicitacoes/minhas").json()
    assert [m["protocolo"] for m in minhas] == [criado["protocolo"]]


def test_envio_com_erros(c: TestClient) -> None:
    r = c.post(
        "/api/processos/TIC.01/solicitacoes",
        json={"respostas": {**COMPLETO, "funcionario": "999999", "mac_address": ""}},
    )
    assert r.status_code == 422
    campos = r.json()["detail"]["campos"]
    assert set(campos) == {"funcionario", "mac_address"}
