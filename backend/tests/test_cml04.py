"""CML.04 (vale-troca e bonificação): dois inícios, botões que enchem tabelas de itens, cálculo
por botão, desvios por tipo e percentual, aprovação e a automação cuja saída volta ao pedido."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.construtor import _info_catalogo
from app.api.processos import get_repo_processos
from app.catalogo.simulado import CatalogoSimulado
from app.construtor.validacao import verificar
from app.infra.exemplos import processos_exemplo, usuarios_exemplo
from app.infra.processos_memoria import RepositorioProcessosMemoria
from app.infra.usuarios import RepositorioUsuariosMemoria
from app.motor.motor import Instancia
from tests.apoio_banco import novo_repo_processos
from tests.test_processos import entrar

# troca de uma venda da loja 101 (2 itens, 919,90), com os três botões apertados
TROCA: dict[str, Any] = {
    "filial": "101",
    "tipo_solicitacao": "troca",
    "venda": "V101-0001",
    "carregar_parcelas": True,
    "carregar_itens": True,
    "adiciona_frete": "N",
    "percentual_bonus": "100",
    "saldo_vale_troca": 0,
    "calcular": True,
    "motivo": "1",
}
BONIFICACAO: dict[str, Any] = {
    "filial": "101",
    "tipo_solicitacao": "bonificacao",
    "cliente": "C003",
    "valor_bonificacao": 150,
    "motivo": "4",
}


@pytest.fixture
def repo() -> RepositorioUsuariosMemoria:
    return RepositorioUsuariosMemoria(usuarios_exemplo())


@pytest.fixture
def procs() -> RepositorioProcessosMemoria:
    return novo_repo_processos(processos_exemplo())


@pytest.fixture
def c(cliente: TestClient, procs: RepositorioProcessosMemoria) -> Iterator[TestClient]:
    cliente.app.dependency_overrides[get_repo_processos] = lambda: procs  # type: ignore[attr-defined]
    entrar(cliente, "ana.ribeiro")
    yield cliente


def _enviar(c: TestClient, respostas: dict[str, Any]) -> str:
    r = c.post("/api/processos/CML.04/solicitacoes", json={"respostas": respostas})
    assert r.status_code == 201, r.text
    return str(r.json()["protocolo"])


def _pedido(procs: RepositorioProcessosMemoria, protocolo: str) -> Instancia:
    inst = procs.instancia(protocolo)
    assert inst is not None
    return inst


def _decidir(c: TestClient, login: str, protocolo: str, decisao: str, **extra: Any) -> Any:
    entrar(c, login)
    t = c.get(f"/api/pedidos/{protocolo}").json()["minha_tarefa"]
    assert t is not None, f"{login} não tem a tarefa"
    return c.post(
        f"/api/tarefas/{t['id']}/decisao",
        json={"decisao": decisao, "versao": t["versao"], **extra},
    )


def test_exemplo_passa_na_verificacao() -> None:
    p = next(x for x in processos_exemplo() if x.codigo == "CML.04")
    assert verificar(p, _info_catalogo(CatalogoSimulado())) == []


def test_cada_funcao_abre_pelo_seu_inicio(c: TestClient) -> None:
    p = c.get("/api/processos/CML.04").json()
    assert [i["id"] for i in p["inicios"]] == ["inicio_loja"]
    campos = {
        x["id"] for ps in p["formulario"]["passos"] for s in ps["secoes"] for x in s["campos"]
    }
    # a parte da aprovação e o vale gerado não aparecem na abertura
    assert {"observacao_aprovacao", "codigo_vale", "mensagem_vale"}.isdisjoint(campos)
    entrar(c, "fernanda.alves")
    p = c.get("/api/processos/CML.04").json()
    assert [i["id"] for i in p["inicios"]] == ["inicio_cx"]


def test_botoes_enchem_as_tabelas_e_calculam(c: TestClient) -> None:
    r = c.get("/api/processos/CML.04/campos/carregar_itens/consulta", params={"venda": "V101-0001"})
    assert r.status_code == 200, r.text
    valores = r.json()["valores"]
    assert len(valores["itens"]) == 2 and valores["valor_troca"] == 919.9


def test_troca_com_100_por_cento_passa_pela_aprovacao_e_gera_o_vale(
    c: TestClient, procs: RepositorioProcessosMemoria
) -> None:
    protocolo = _enviar(c, TROCA)
    inst = _pedido(procs, protocolo)
    # o servidor refaz os botões: tabelas, somas e cálculo vêm do banco, não do navegador
    assert [p["pagamento"] for p in inst.dados["parcelas"]] == [
        "CARTÃO DE CRÉDITO 1/2",
        "CARTÃO DE CRÉDITO 2/2",
    ]
    assert len(inst.dados["itens_venda"]) == 2
    assert inst.dados["cliente_nome"] == "ADRIANA FONSECA MELO"
    assert inst.dados["valor_bonus"] == 919.9
    assert inst.etapa_atual == "aprovar"
    # esperando a aprovação: só ela aparece, as próximas (vale, fim) ainda não
    etapas = c.get(f"/api/pedidos/{protocolo}").json()["etapas"]
    assert [(e["id"], e["estado"]) for e in etapas] == [("aprovar", "atual")]

    r = _decidir(c, "igor.santos", protocolo, "aprovado", dados={"observacao_aprovacao": "Ok."})
    assert r.status_code == 200, r.text
    inst = _pedido(procs, protocolo)
    assert inst.status == "concluida"
    assert inst.dados["observacao_aprovacao"] == "Ok."
    # a saída da automação voltou para o pedido
    assert inst.dados["codigo_vale"] == f"VT{''.join(ch for ch in protocolo if ch.isdigit())}"
    assert "R$ 919,90" in inst.dados["mensagem_vale"]
    assert inst.execucoes[-1].parametros["@cpf_troca"] == "000.000.011-01"
    etapas = c.get(f"/api/pedidos/{protocolo}").json()["etapas"]
    assert [e["estado"] for e in etapas] == ["feito", "feito", "feito"]  # aprovar, vale e fim


def test_troca_com_bonus_menor_termina_sem_aprovacao(
    c: TestClient, procs: RepositorioProcessosMemoria
) -> None:
    protocolo = _enviar(c, {**TROCA, "percentual_bonus": "30", "adiciona_frete": "S"})
    inst = _pedido(procs, protocolo)
    assert inst.status == "concluida" and not inst.tarefas and not inst.execucoes
    assert inst.dados["valor_bonus"] == 275.97
    assert "codigo_vale" not in inst.dados
    # a página do pedido só mostra o caminho percorrido: nada de aprovação nem de vale
    etapas = c.get(f"/api/pedidos/{protocolo}").json()["etapas"]
    assert [e["tipo"] for e in etapas] == ["fim"]
    assert all(e["estado"] == "feito" for e in etapas)


def test_troca_sem_apertar_o_calculo_nao_envia(c: TestClient) -> None:
    r = c.post(
        "/api/processos/CML.04/solicitacoes",
        json={"respostas": {**TROCA, "calcular": ""}},
    )
    assert r.status_code == 422
    assert "calcular" in r.json()["detail"]["campos"]


def test_bonificacao_reprovada_nao_gera_vale(
    c: TestClient, procs: RepositorioProcessosMemoria
) -> None:
    protocolo = _enviar(c, BONIFICACAO)
    inst = _pedido(procs, protocolo)
    assert inst.dados["bon_cliente_cpf"] == "000.000.013-63"
    assert inst.etapa_atual == "aprovar"
    r = _decidir(c, "igor.santos", protocolo, "reprovado", observacao="Sem motivo suficiente.")
    assert r.status_code == 200, r.text
    inst = _pedido(procs, protocolo)
    assert inst.status == "reprovada" and not inst.execucoes


def test_bonificacao_aprovada_gera_vale_com_o_valor_informado(
    c: TestClient, procs: RepositorioProcessosMemoria
) -> None:
    protocolo = _enviar(c, BONIFICACAO)
    assert _decidir(c, "igor.santos", protocolo, "aprovado").status_code == 200
    inst = _pedido(procs, protocolo)
    assert "R$ 150,00" in inst.dados["mensagem_vale"]


def test_verificacao_acusa_saida_para_campo_apagado() -> None:
    p = next(x for x in processos_exemplo() if x.codigo == "CML.04").model_copy(deep=True)
    etapa = next(e for e in p.etapas if e.id == "gerar_vale")
    etapa.saidas = {"codigo_vale": "nao_existe", "coluna_inventada": "codigo_vale"}
    msgs = [x.mensagem for x in verificar(p, _info_catalogo(CatalogoSimulado()))]
    assert any("campo apagado" in m for m in msgs)
    assert any("coluna_inventada" in m for m in msgs)
