"""Administração › Fontes de dados: habilitar, uso, testar e reler do banco."""

import os
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.catalogo.fontes import (
    ItemCatalogo,
    RepositorioCatalogoMemoria,
    eh_copia,
    prefixo,
    prefixos_parecidos,
)
from app.catalogo.fontes_banco import RepositorioCatalogoSql
from app.catalogo.simulado import CatalogoSimulado, ProcedureNaoLiberada
from tests import apoio_banco

URL = "/api/admin/fontes"


def _admin(cliente: TestClient) -> TestClient:
    cliente.post("/auth/dev-login", json={"login": "admin"})
    return cliente


def test_copias_e_prefixos() -> None:
    assert eh_copia("CML01_X_BKP") and eh_copia("CML01_X_BKP_20250101")
    assert eh_copia("TIC01_Y_TESTE") and eh_copia("TIC01_Y_dev") and eh_copia("A_20261115")
    assert not eh_copia("CML01_ALTERAR_VENDEDOR_VENDA_NEW")
    assert prefixo("CML01_LISTA") == "CML01" and prefixo("VW_LOJAS") is None
    assert prefixos_parecidos(["CML05_A", "CMLO5_B", "CML01_C"]) == [("CML05", "CMLO5")]


def test_so_admin(cliente: TestClient) -> None:
    cliente.post("/auth/dev-login", json={"login": "joao"})
    assert cliente.get(URL).status_code == 403


def test_lista_tudo_do_banco(cliente: TestClient) -> None:
    dados = _admin(cliente).get(URL).json()
    nomes = {o["nome"]: o for o in dados["objetos"]}
    assert nomes["CML01_ALTERAR_VENDEDOR_VENDA_NEW"]["habilitada"]
    bkp = nomes["CML01_ALTERAR_VENDEDOR_VENDA_NEW_BKP"]
    assert bkp["copia"] and not bkp["habilitada"]
    assert dados["prefixos_parecidos"] == []  # no exemplo não há prefixos parecidos
    assert not any(n.startswith("CML05") for n in nomes)
    assert {"codigo": "CML.04", "nome": "Vale-troca e bonificação"} in dados["processos"]
    usos = [u["codigo"] for u in nomes["CML01_ALTERAR_VENDEDOR_VENDA_NEW"]["usado_em"]]
    assert usos == ["CML.01"]
    assert nomes["VW_LOJAS_ATIVAS"]["usos"] == ["lista"]
    assert "@chave_execucao" not in nomes["TIC01_LIBERA_ACESSOS"]["parametros"]


def test_desabilitar_tira_do_construtor_e_do_motor(cliente: TestClient) -> None:
    _admin(cliente)
    nome = "TIC01_LISTA_FILIAIS"
    r = cliente.put(f"{URL}/{nome}", json={"habilitada": False})
    assert r.status_code == 200 and r.json()["alterado_por"] == "admin"
    catalogo = [p["nome"] for p in cliente.get("/api/admin/catalogo").json()]
    assert nome not in catalogo
    from app.api import processos

    with pytest.raises(ProcedureNaoLiberada):
        processos._catalogo.listar(nome, {})
    cliente.put(f"{URL}/{nome}", json={"habilitada": True})
    assert processos._catalogo.listar(nome, {})


def test_uso_e_descricao(cliente: TestClient) -> None:
    _admin(cliente)
    r = cliente.put(f"{URL}/VW_LOJAS_ATIVAS", json={"tipo": "acao"})
    assert r.status_code == 422  # view não grava
    r = cliente.put(
        f"{URL}/TIC01_LISTA_FILIAIS_DEV", json={"habilitada": True, "descricao": "  A  b "}
    )
    assert r.json()["descricao"] == "A b" and r.json()["habilitada"]
    assert cliente.put(f"{URL}/NAO_EXISTE", json={"habilitada": True}).status_code == 404


def test_testar(cliente: TestClient) -> None:
    _admin(cliente)
    r = cliente.post(f"{URL}/TIC01_LISTA_FUNCIONARIOS/testar", json={"parametros": {"@filial": ""}})
    assert r.status_code == 200 and r.json()["ok"] and "rotulo" in r.json()["colunas"]
    # a ação grava dados: não se testa aqui
    r = cliente.post(f"{URL}/TIC01_LIBERA_ACESSOS/testar", json={"parametros": {}})
    assert r.status_code == 422
    # dá para testar antes de habilitar
    r = cliente.post(f"{URL}/TIC01_LISTA_FILIAIS_DEV/testar", json={"parametros": {}})
    assert r.json()["ok"] and r.json()["linhas"] == []
    r = cliente.post(f"{URL}/TIC01_LISTA_FUNCIONARIOS/testar", json={"parametros": {"@x": 1}})
    assert not r.json()["ok"] and "desconhecidos" in r.json()["erro"]


def test_atualizar_do_banco(cliente: TestClient) -> None:
    _admin(cliente)
    r = cliente.post(f"{URL}/atualizar").json()
    assert r["mudancas"] == [] and r["lidos"] > 30
    assert cliente.get(URL).json()["lido_em"] is not None
    # a procedure mudou no banco depois da última leitura: o catálogo avisa
    from app.api import processos

    nome = "CML01_ALTERAR_VENDEDOR_VENDA_NEW"
    item = processos._catalogo.item(nome)
    assert item is not None
    processos._catalogo.config.salvar(
        ItemCatalogo(**{**item.__dict__, "parametros": ("@protocolo",), "colunas": ()})
    )
    mud = cliente.post(f"{URL}/atualizar").json()["mudancas"]
    assert [m["nome"] for m in mud] == [nome]
    assert mud[0]["parametros_antes"] == ["@protocolo"]
    assert [u["codigo"] for u in mud[0]["usado_em"]] == ["CML.01"]


def _bancos() -> list[str]:
    return ["sqlite"] + (["postgres"] if os.environ.get("BPM_TESTE_BANCO_URL") else [])


@pytest.fixture(params=["memoria", *_bancos()])
def config(request: pytest.FixtureRequest) -> RepositorioCatalogoMemoria:
    if request.param == "memoria":
        return RepositorioCatalogoMemoria()
    sessoes = apoio_banco.sqlite() if request.param == "sqlite" else apoio_banco.postgres()
    return RepositorioCatalogoSql(sessoes)


def test_catalogo_memoria_e_banco(config: RepositorioCatalogoMemoria) -> None:
    catalogo = CatalogoSimulado(config)
    assert "TIC01_LISTA_FILIAIS" in {p.nome for p in catalogo.procedures()}
    em = datetime(2026, 12, 11, 10, 30, tzinfo=UTC)
    config.salvar(
        ItemCatalogo(
            "TIC01_LISTA_FILIAIS",
            False,
            "lista",
            "Filiais",
            ("@tipo_funcionario",),
            ("id", "rotulo"),
            "admin",
            em,
            em,
        )
    )
    lido = config.obter("TIC01_LISTA_FILIAIS")
    assert lido is not None and lido.alterado_em == em and lido.parametros == ("@tipo_funcionario",)
    assert "TIC01_LISTA_FILIAIS" not in {p.nome for p in catalogo.procedures()}
    config.salvar_varios([ItemCatalogo("TIC01_LISTA_FILIAIS_DEV", True, "consulta", "Produtos")])
    ativa = {p.nome: p for p in catalogo.procedures()}["TIC01_LISTA_FILIAIS_DEV"]
    assert ativa.tipo == "consulta" and ativa.descricao == "Produtos"
    assert [i.nome for i in config.listar()] == ["TIC01_LISTA_FILIAIS", "TIC01_LISTA_FILIAIS_DEV"]
