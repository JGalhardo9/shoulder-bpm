from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.processos import get_repo_processos
from app.catalogo.simulado import CatalogoSimulado
from app.construtor.validacao import ProcedureInfo, verificar
from app.formularios.esquema import TipoCampo
from app.infra.exemplos import processos_exemplo, usuarios_exemplo
from app.infra.processos_memoria import RepositorioProcessosMemoria
from app.infra.usuarios import RepositorioUsuariosMemoria
from tests.test_processos import CML01_LOJA, entrar, enviar

URL = "/api/admin/construtor/processos"


@pytest.fixture
def repo() -> RepositorioUsuariosMemoria:
    return RepositorioUsuariosMemoria(usuarios_exemplo())


@pytest.fixture
def c(cliente: TestClient) -> Iterator[TestClient]:
    procs = RepositorioProcessosMemoria(processos_exemplo())
    cliente.app.dependency_overrides[get_repo_processos] = lambda: procs  # type: ignore[attr-defined]
    entrar(cliente, "admin")
    yield cliente


def _catalogo() -> dict[str, ProcedureInfo]:
    return {
        p.nome: ProcedureInfo(p.tipo, tuple(x for x in p.parametros if x != "@chave_execucao"))
        for p in CatalogoSimulado().procedures()
    }


def _mensagens(rascunho: dict[str, Any]) -> list[str]:
    return [p["mensagem"] for p in rascunho["problemas"]]


# ---------- verificação ----------


def test_exemplos_passam_na_verificacao() -> None:
    for p in processos_exemplo():
        assert verificar(p, _catalogo()) == [], p.codigo


def test_verificacao_aponta_os_erros_da_especificacao() -> None:
    p = processos_exemplo()[1].model_copy(deep=True)  # CML.01
    aprov = p.etapas[1]
    aprov.prazo_dias_uteis = None
    aprov.responsavel = None
    p.etapas[2].parametros.pop("@filial")
    p.formulario.passos[0].secoes[0].campos[0].mostrar_quando = {
        "campo": "nao_existe",
        "op": "=",
        "valor": 1,
    }
    msgs = [x.mensagem for x in verificar(p, _catalogo())]
    assert any("não tem responsável" in m for m in msgs)
    assert any("@filial" in m and "não está ligado" in m for m in msgs)
    assert any("nao_existe" in m for m in msgs)


# ---------- API ----------


def test_construtor_so_para_dev(c: TestClient) -> None:
    entrar(c, "ana.ribeiro")
    assert c.get(URL).status_code == 403
    assert c.get("/api/admin/catalogo").status_code == 403


def test_lista_e_catalogo(c: TestClient) -> None:
    codigos = [p["codigo"] for p in c.get(URL).json()]
    assert codigos == ["CML.01", "TIC.01"]
    nomes = {p["nome"]: p for p in c.get("/api/admin/catalogo").json()}
    assert nomes["TIC01_LISTA_FUNCIONARIOS"]["parametros"] == ["@filial"]
    assert "@chave_execucao" not in nomes["TIC01_LIBERA_ACESSOS"]["parametros"]


def test_rascunho_de_processo_antigo_ganha_desenho(c: TestClient) -> None:
    r = c.get(f"{URL}/CML.01/rascunho").json()
    p = r["processo"]
    assert p["versao"] == 2 and r["versao_publicada"] == 1
    assert p["transicoes"][0] == ["inicio", "aprovacao_gerencia"]
    assert all(e["posicao"] is not None for e in p["etapas"])
    assert r["problemas"] == []


def test_criar_editar_e_publicar(c: TestClient) -> None:
    r = c.post(URL, json={"codigo": "RH.01", "nome": "Pedido de uniforme", "area": "RH"})
    assert r.status_code == 201
    assert any("nenhum campo" in m for m in _mensagens(r.json()))
    assert c.post(URL, json={"codigo": "RH.01", "nome": "Outro", "area": "RH"}).status_code == 409
    assert c.post(f"{URL}/RH.01/publicar").status_code == 422  # ainda com problemas

    p = r.json()["processo"]
    p["formulario"]["passos"][0]["secoes"][0]["campos"] = [
        {"id": "quantidade", "tipo": "numero", "rotulo": "Quantidade", "obrigatorio": True}
    ]
    r = c.put(f"{URL}/RH.01/rascunho", json=p)
    assert r.status_code == 200 and r.json()["problemas"] == []

    r = c.post(f"{URL}/RH.01/publicar")
    assert r.status_code == 200 and r.json()["versao_publicada"] == 1
    entrar(c, "ana.ribeiro")
    assert "RH.01" in [x["codigo"] for x in c.get("/api/processos").json()]
    assert enviar(c, "RH.01", {"quantidade": 3})


def test_rascunho_invalido_e_recusado(c: TestClient) -> None:
    p = c.get(f"{URL}/TIC.01/rascunho").json()["processo"]
    p["etapas"][0]["id"] = "Com Espaço"
    r = c.put(f"{URL}/TIC.01/rascunho", json=p)
    assert r.status_code == 422


def test_republicar_nao_afeta_pedido_aberto(c: TestClient) -> None:
    entrar(c, "ana.ribeiro")
    protocolo = enviar(c, "CML.01", CML01_LOJA)  # aberto na versão 1, com aprovação

    entrar(c, "admin")
    p = c.get(f"{URL}/CML.01/rascunho").json()["processo"]
    # versão 2: tira a aprovação (início liga direto na automação)
    p["etapas"] = [e for e in p["etapas"] if e["id"] != "aprovacao_gerencia"]
    p["transicoes"] = [["inicio", "alterar_vendedora"], ["alterar_vendedora", "fim"]]
    assert c.put(f"{URL}/CML.01/rascunho", json=p).json()["problemas"] == []
    assert c.post(f"{URL}/CML.01/publicar").json()["versao_publicada"] == 2

    # pedido antigo continua esperando a gerência e termina na versão 1
    entrar(c, "bruno.costa")
    pedido = c.get(f"/api/pedidos/{protocolo}").json()
    assert [e["id"] for e in pedido["etapas"]][0] == "aprovacao_gerencia"
    t = pedido["minha_tarefa"]
    r = c.post(
        f"/api/tarefas/{t['id']}/decisao", json={"decisao": "aprovado", "versao": t["versao"]}
    )
    assert r.json()["status"] == "concluida"

    # pedido novo já usa a versão 2: conclui sem aprovação
    entrar(c, "ana.ribeiro")
    novo = enviar(c, "CML.01", CML01_LOJA)
    assert c.get(f"/api/pedidos/{novo}").json()["status"] == "concluida"


def test_opcoes_na_previa(c: TestClient) -> None:
    campo: dict[str, Any] = {
        "id": "func",
        "tipo": "lista",
        "rotulo": "Funcionário",
        "lista": {"procedure": "TIC01_LISTA_FUNCIONARIOS", "parametros": {"@filial": "filial"}},
    }
    r = c.post(f"{URL}/TIC.01/rascunho/opcoes", json={"campo": campo, "valores": {"filial": "102"}})
    assert {o["valor"] for o in r.json()} == {"200201", "200202"}
    campo["lista"]["procedure"] = "XP_CMDSHELL"  # fora do catálogo: nada
    r = c.post(f"{URL}/TIC.01/rascunho/opcoes", json={"campo": campo, "valores": {}})
    assert r.json() == []


def test_processo_antigo_ganha_desenho_bpmn_com_raias(c: TestClient) -> None:
    import xml.etree.ElementTree as ET

    r = c.get(f"{URL}/CML.01/rascunho").json()["processo"]
    assert [x["nome"] for x in r["raias"]] == ["Solicitante", "Gerência Comercial", "Sistema"]
    assert r["raias"][0]["responsavel"]["tipo"] == "solicitante"
    raiz = ET.fromstring(r["bpmn"])
    ns = {"bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL"}
    assert len(raiz.findall(".//bpmn:lane", ns)) == 3
    assert len(raiz.findall(".//bpmn:userTask", ns)) == 1
    assert len(raiz.findall(".//bpmn:sequenceFlow", ns)) == 3


def test_responsavel_gerente_da_loja(c: TestClient) -> None:
    # Ana ganha a Shoulder na subfunção; um pedido da loja 101 cai para ela aprovar
    lojas = {x["id"]: x for x in c.get("/api/admin/lojas").json()}
    ana = next(u for u in c.get("/api/admin/usuarios").json() if u["login"] == "ana.ribeiro")
    c.put(f"/api/admin/usuarios/{ana['id']}/subfuncao", json={"marcas": ["Shoulder"]})
    assert lojas["101"]["marca"] == "Shoulder"

    p = c.get(f"{URL}/CML.01/rascunho").json()["processo"]
    aprov = next(e for e in p["etapas"] if e["tipo"] == "aprovacao")
    aprov["responsavel"] = {
        "descricao": "Gerente da loja",
        "tipo": "gerente_loja",
        "campoLoja": "filial",
    }
    r = c.put(f"{URL}/CML.01/rascunho", json=p)
    assert r.json()["problemas"] == []
    c.post(f"{URL}/CML.01/publicar")

    entrar(c, "bruno.costa")
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "ana.ribeiro")
    assert [t["protocolo"] for t in c.get("/api/tarefas/minhas").json()] == [protocolo]


def test_responsavel_sem_configuracao_aparece_na_verificacao(c: TestClient) -> None:
    p = c.get(f"{URL}/CML.01/rascunho").json()["processo"]
    aprov = next(e for e in p["etapas"] if e["tipo"] == "aprovacao")
    aprov["responsavel"] = {"descricao": "Gerente da loja", "tipo": "gerente_loja"}
    msgs = [x["mensagem"] for x in c.put(f"{URL}/CML.01/rascunho", json=p).json()["problemas"]]
    assert any("campo está a loja" in m for m in msgs)


# ---------- versões antigas e apagar processo ----------


def test_versoes_antigas_e_restaurar(c: TestClient) -> None:
    entrar(c, "ana.ribeiro")
    enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "admin")
    p = c.get(f"{URL}/CML.01/rascunho").json()["processo"]
    p["nome"] = "Troca de vendedora"
    c.put(f"{URL}/CML.01/rascunho", json=p)
    c.post(f"{URL}/CML.01/publicar")

    versoes = c.get(f"{URL}/CML.01/versoes").json()
    assert [(v["versao"], v["atual"]) for v in versoes] == [(2, True), (1, False)]
    assert versoes[0]["publicada_por"] == "admin"
    assert (versoes[1]["pedidos"], versoes[1]["pedidos_em_andamento"]) == (1, 1)

    antiga = c.get(f"{URL}/CML.01/versoes/1").json()
    assert antiga["nome"] == "Alteração de Vendedores nos Tickets" and antiga["bpmn"]
    assert c.get(f"{URL}/CML.01/versoes/9").status_code == 404

    r = c.post(f"{URL}/CML.01/versoes/1/restaurar").json()
    assert (r["processo"]["nome"], r["processo"]["versao"]) == (
        "Alteração de Vendedores nos Tickets",
        3,
    )
    assert r["versao_publicada"] == 2  # a v2 segue no ar até publicar


def test_apagar_processo(c: TestClient) -> None:
    entrar(c, "ana.ribeiro")
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "admin")
    r = c.delete(f"{URL}/CML.01")
    assert r.status_code == 409 and "andamento" in r.json()["detail"]

    entrar(c, "bruno.costa")
    t = c.get(f"/api/pedidos/{protocolo}").json()["minha_tarefa"]
    c.post(f"/api/tarefas/{t['id']}/decisao", json={"decisao": "aprovado", "versao": t["versao"]})

    entrar(c, "admin")
    assert c.delete(f"{URL}/CML.01").status_code == 204
    assert "CML.01" not in {x["codigo"] for x in c.get(URL).json()}
    assert "CML.01" not in {x["codigo"] for x in c.get("/api/processos").json()}
    assert c.get("/api/processos/CML.01").status_code == 404
    # o pedido já feito continua consultável, e o código (citado nele) não é reaproveitado
    entrar(c, "ana.ribeiro")
    assert c.get(f"/api/pedidos/{protocolo}").json()["status"] == "concluida"
    entrar(c, "admin")
    novo = {"codigo": "CML.01", "nome": "Outro processo", "area": "Comercial"}
    r = c.post(URL, json=novo)
    assert r.status_code == 409 and "tem pedidos no histórico" in r.json()["detail"]


def test_responsavel_por_funcao(c: TestClient) -> None:
    entrar(c, "admin")
    p = c.get(f"{URL}/CML.01/rascunho").json()["processo"]
    aprov = next(e for e in p["etapas"] if e["id"] == "aprovacao_gerencia")
    aprov["responsavel"] = {"descricao": "Sumiu", "tipo": "funcao", "funcao": "nao_existe"}
    assert any("apagada" in m for m in _mensagens(c.put(f"{URL}/CML.01/rascunho", json=p).json()))

    c.post("/api/admin/funcoes", json={"nome": "Sem gente"})
    aprov["responsavel"] = {"descricao": "Sem gente", "tipo": "funcao", "funcao": "sem_gente"}
    assert any("ninguém" in m for m in _mensagens(c.put(f"{URL}/CML.01/rascunho", json=p).json()))

    # a função RH (Carla) passa a aprovar
    aprov["responsavel"] = {"descricao": "RH", "tipo": "funcao", "funcao": "rh"}
    assert c.put(f"{URL}/CML.01/rascunho", json=p).json()["problemas"] == []
    c.post(f"{URL}/CML.01/publicar")
    entrar(c, "ana.ribeiro")
    enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "carla.souza")
    assert len(c.get("/api/tarefas/minhas").json()) == 1


def test_erro_de_formato_diz_onde_esta(c: TestClient) -> None:
    rascunho = c.get(f"{URL}/TIC.01/rascunho").json()["processo"]

    sem_nome = {k: v for k, v in rascunho.items() if k != "nome"}
    r = c.put(f"{URL}/TIC.01/rascunho", json=sem_nome)
    assert r.status_code == 422
    assert r.json()["detail"] == {
        "mensagem": "O processo ficou sem nome. Escreva o nome dele.",
        "onde": "comecar",
        "item": None,
    }

    raia = {k: v for k, v in rascunho["raias"][0].items() if k != "nome"}
    r = c.put(f"{URL}/TIC.01/rascunho", json={**rascunho, "raias": [raia]})
    detalhe = r.json()["detail"]
    assert detalhe["onde"] == "etapas" and detalhe["item"] == raia["id"]
    assert "ficou sem nome" in detalhe["mensagem"]

    passos = rascunho["formulario"]["passos"]
    passos[0]["secoes"][0]["campos"][0]["id"] = "Nome Inválido"
    r = c.put(f"{URL}/TIC.01/rascunho", json=rascunho)
    detalhe = r.json()["detail"]
    assert detalhe["onde"] == "formulario"
    assert detalhe["mensagem"].startswith("Formulário › Aba 1 › Bloco 1: confira o identificador")


def test_codigo_de_processo_apagado_sem_pedidos_pode_ser_usado_de_novo(c: TestClient) -> None:
    novo = {"codigo": "TH.01", "nome": "Treinamento", "area": "RH"}
    assert c.post(URL, json=novo).status_code == 201
    r = c.post(URL, json=novo)
    assert r.status_code == 409 and "Já existe um processo" in r.json()["detail"]
    assert c.delete(f"{URL}/TH.01").status_code == 204
    # nunca teve pedido: o código fica livre
    assert c.post(URL, json={**novo, "nome": "Treinamento novo"}).status_code == 201


def test_etapas_do_pedido_seguem_a_ordem_do_fluxo() -> None:
    from app.construtor.definicao import Processo

    # as formas foram criadas nesta ordem: início, fim e depois as atividades
    p = Processo.model_validate(
        {
            "codigo": "RH.01",
            "nome": "Pedido de uniforme",
            "area": "RH",
            "formulario": {"passos": [{"titulo": "Pedido", "secoes": [{"campos": []}]}]},
            "etapas": [
                {"id": "inicio", "tipo": "inicio", "titulo": "Início"},
                {"id": "fim", "tipo": "fim", "titulo": "Fim"},
                {"id": "preencher", "tipo": "tarefa", "titulo": "Preencher"},
                {"id": "aprovacao", "tipo": "aprovacao", "titulo": "Aprovação"},
            ],
            "transicoes": [
                ["inicio", "preencher"],
                ["preencher", "aprovacao"],
                ["aprovacao", "fim"],
            ],
        }
    )
    assert [e.id for e in p.etapas_em_ordem()] == ["inicio", "preencher", "aprovacao", "fim"]


def test_verificacao_dos_valores_por_condicao() -> None:
    from app.formularios.esquema import Opcao, ValorCondicional

    p = processos_exemplo()[1].model_copy(deep=True)  # CML.01
    campo = p.formulario.passos[0].secoes[0].campos[0]
    campo.tipo = TipoCampo.ESCOLHA_UNICA
    campo.opcoes = [Opcao(valor="100", rotulo="100 reais")]
    campo.valores_por_condicao = [
        ValorCondicional(se={"campo": "nao_existe", "op": "=", "valor": "x"}, valor="100"),
        ValorCondicional(se={"campo": campo.id, "op": "preenchido"}, valor="999"),
    ]
    msgs = [x.mensagem for x in verificar(p, _catalogo())]
    assert any("regra 1" in m and "nao_existe" in m for m in msgs)
    assert any("regra 2" in m and "próprio componente" in m for m in msgs)
    assert any("regra 2" in m and "não está nas opções" in m for m in msgs)


def test_apagar_versao(c: TestClient) -> None:
    # única versão: não apaga
    assert c.delete(f"{URL}/CML.01/versoes/1").status_code == 409
    p = c.get(f"{URL}/CML.01/rascunho").json()["processo"]
    c.put(f"{URL}/CML.01/rascunho", json=p)
    assert c.post(f"{URL}/CML.01/publicar").json()["versao_publicada"] == 2

    # versão com pedido: não apaga
    entrar(c, "ana.ribeiro")
    enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "admin")
    r = c.delete(f"{URL}/CML.01/versoes/2")
    assert r.status_code == 409
    assert "tem pedidos" in r.json()["detail"]

    # versão 3 sem pedidos: apaga e a 2 volta ao ar
    c.put(f"{URL}/CML.01/rascunho", json=p)
    assert c.post(f"{URL}/CML.01/publicar").json()["versao_publicada"] == 3
    assert c.delete(f"{URL}/CML.01/versoes/3").status_code == 204
    versoes = c.get(f"{URL}/CML.01/versoes").json()
    assert [v["versao"] for v in versoes] == [2, 1]
    assert versoes[0]["atual"]
    assert c.get(f"{URL}/CML.01/rascunho").json()["processo"]["versao"] == 3


def test_verificacao_do_campo_da_loja_da_funcao() -> None:
    p = processos_exemplo()[1].model_copy(deep=True)  # CML.01
    aprovacao = next(e for e in p.etapas if e.responsavel and e.responsavel.funcao)
    assert aprovacao.responsavel is not None
    aprovacao.responsavel.campo_loja = "sumiu"
    msgs = [x.mensagem for x in verificar(p, _catalogo())]
    assert any("loja do campo “sumiu”" in m for m in msgs)
