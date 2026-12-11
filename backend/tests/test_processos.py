from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.processos import get_repo_processos
from app.infra.exemplos import processos_exemplo, usuarios_exemplo
from app.infra.processos_memoria import RepositorioProcessosMemoria
from app.infra.usuarios import RepositorioUsuariosMemoria
from tests.apoio_banco import novo_repo_processos
from tests.test_formularios import COMPLETO

CML01_LOJA: dict[str, Any] = {
    "filial": "101",
    "tipo_alteracao": "loja",
    "vendedor_entre_lojas": "nao",
    "ticket": "0025847",
    "altera_ticket": "uma",
    "nova_vendedora": "E102",
    "evidencias": [{"nome": "cupom.jpg", "tamanho": 1200}],
    "motivo": "Vendedora E102 não estava com o nome no sistema no dia da venda.",
}


@pytest.fixture
def repo() -> RepositorioUsuariosMemoria:  # substitui o do conftest: com pessoas de exemplo
    return RepositorioUsuariosMemoria(usuarios_exemplo())


@pytest.fixture
def procs() -> RepositorioProcessosMemoria:
    return novo_repo_processos(processos_exemplo())


@pytest.fixture
def c(cliente: TestClient, procs: RepositorioProcessosMemoria) -> Iterator[TestClient]:
    cliente.app.dependency_overrides[get_repo_processos] = lambda: procs  # type: ignore[attr-defined]
    entrar(cliente, "ana.ribeiro")
    yield cliente


def entrar(c: TestClient, login: str) -> None:
    assert c.post("/auth/dev-login", json={"login": login}).status_code == 200


def enviar(c: TestClient, codigo: str, respostas: dict[str, Any]) -> str:
    r = c.post(f"/api/processos/{codigo}/solicitacoes", json={"respostas": respostas})
    assert r.status_code == 201, r.text
    return str(r.json()["protocolo"])


# ---------- lista, busca e formulário ----------


def test_lista_e_busca(c: TestClient) -> None:
    assert [p["codigo"] for p in c.get("/api/processos").json()] == [
        "CML.01",
        "CML.04",
        "RHU.01",
        "TIC.01",
    ]
    casos = {
        "liberar acesso para funcionária nova": "TIC.01",
        "tic01": "TIC.01",
        "wi-fi": "TIC.01",
        "trocar vendedora do ticket": "CML.01",
        "cml01": "CML.01",
    }
    for termo, esperado in casos.items():
        achados = [p["codigo"] for p in c.get("/api/processos", params={"q": termo}).json()]
        assert achados[0] == esperado, termo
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
    assert c.get("/api/processos/XYZ").status_code == 404


def test_listas_dependem_do_campo_anterior(c: TestClient) -> None:
    url = "/api/processos/TIC.01/campos"
    filiais = c.get(f"{url}/filial/opcoes", params={"tipo_funcionario": "loja"}).json()
    assert "900" not in [f["valor"] for f in filiais]
    assert c.get(f"{url}/funcionario/opcoes").json() == []
    func = c.get(f"{url}/funcionario/opcoes", params={"filial": "101"}).json()
    assert next(f for f in func if f["valor"] == "200101")["extras"]["cargo"] == "GERENTE LOJA"
    assert c.get(f"{url}/desconto/opcoes").status_code == 400


def test_opcoes_de_coluna_de_tabela(c: TestClient) -> None:
    r = c.get("/api/processos/CML.01/campos/itens/opcoes", params={"coluna": "nova_vendedora"})
    assert len(r.json()) == 7


# ---------- TIC.01: sem aprovação ----------


def test_tic01_conclui_sozinho(c: TestClient) -> None:
    adulterado = {**COMPLETO, "requisicao_nome": "outra.pessoa", "funcionario_cargo": "DIRETOR"}
    protocolo = enviar(c, "TIC.01", adulterado)
    pedido = c.get(f"/api/pedidos/{protocolo}").json()
    assert pedido["status"] == "concluida"
    assert [e["estado"] for e in pedido["etapas"]] == ["feito", "feito"]
    dados = {cp["rotulo"]: cp["valor"] for passo in pedido["dados"] for cp in passo["campos"]}
    assert dados["Requisição - Nome"] == "ana.ribeiro"  # não aceitou o valor enviado
    assert dados["Funcionário Cargo"] == "GERENTE LOJA"  # veio da lista
    assert dados["Filial Origem"] == "SHOULDER CENTRO"  # rótulo, não o código
    assert c.get("/api/tarefas/minhas").json() == []


def test_tic01_erros_de_campo(c: TestClient) -> None:
    r = c.post(
        "/api/processos/TIC.01/solicitacoes",
        json={"respostas": {**COMPLETO, "funcionario": "999999", "mac_address": ""}},
    )
    assert r.status_code == 422
    assert set(r.json()["detail"]["campos"]) == {"funcionario", "mac_address"}


# ---------- CML.01: aprovação da Gerência Comercial ----------


def test_cml01_aprovado_pela_gerencia(c: TestClient) -> None:
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    pedido = c.get(f"/api/pedidos/{protocolo}").json()
    assert pedido["status"] == "em_andamento"
    assert pedido["situacao"].startswith(
        "Aguardando aprovação gerência comercial · com Bruno Costa"
    )
    assert pedido["minha_tarefa"] is None  # a Ana não aprova o próprio pedido

    entrar(c, "bruno.costa")
    tarefas = c.get("/api/tarefas/minhas").json()
    assert [t["protocolo"] for t in tarefas] == [protocolo]
    tarefa = c.get(f"/api/pedidos/{protocolo}").json()["minha_tarefa"]
    r = c.post(
        f"/api/tarefas/{tarefa['id']}/decisao",
        json={"decisao": "aprovado", "observacao": "Ok", "versao": tarefa["versao"]},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "concluida"
    assert [e["estado"] for e in r.json()["etapas"]] == ["feito", "feito", "feito"]

    # aprovar de novo (outra aba): conflito
    r = c.post(
        f"/api/tarefas/{tarefa['id']}/decisao",
        json={"decisao": "aprovado", "versao": tarefa["versao"]},
    )
    assert r.status_code == 409
    entrar(c, "ana.ribeiro")
    meus = c.get("/api/pedidos/meus").json()
    assert meus[0]["situacao"] == "Concluída"


def test_cml01_reprovado_exige_motivo(c: TestClient) -> None:
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "bruno.costa")
    tarefa = c.get(f"/api/pedidos/{protocolo}").json()["minha_tarefa"]
    url = f"/api/tarefas/{tarefa['id']}/decisao"
    r = c.post(url, json={"decisao": "reprovado", "observacao": "", "versao": tarefa["versao"]})
    assert r.status_code == 422
    r = c.post(
        url, json={"decisao": "reprovado", "observacao": "Sem cupom", "versao": tarefa["versao"]}
    )
    pedido = r.json()
    assert pedido["status"] == "reprovada"
    # só o que o pedido percorreu: reprovado na aprovação, a automação e o fim não aparecem
    assert [e["estado"] for e in pedido["etapas"]] == ["feito"]
    assert pedido["eventos"][1]["detalhe"] == "Sem cupom"


def test_cml01_tabela_valida_vendedora_da_lista(c: TestClient) -> None:
    cross = {
        **CML01_LOJA,
        "tipo_alteracao": "cross_vitrine",
        "pedidos_cross": [{"pedido": "123456789-01", "nova_vendedora": "XXXX"}],
    }
    r = c.post("/api/processos/CML.01/solicitacoes", json={"respostas": cross})
    assert r.status_code == 422
    assert "pedidos_cross" in r.json()["detail"]["campos"]
    cross["pedidos_cross"][0]["nova_vendedora"] = "E301"
    protocolo = enviar(c, "CML.01", cross)
    dados = c.get(f"/api/pedidos/{protocolo}").json()["dados"]
    tabela = next(cp for p in dados for cp in p["campos"] if cp["linhas"])
    assert tabela["linhas"][0]["Nova vendedora"] == "E301 - CAMILA DUARTE SILVA"


def test_quem_nao_esta_envolvido_nao_ve_o_pedido(c: TestClient) -> None:
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "diego.lima")
    assert c.get(f"/api/pedidos/{protocolo}").status_code == 404
    entrar(c, "admin")  # DEV vê tudo
    assert c.get(f"/api/pedidos/{protocolo}").status_code == 200


def test_comentario_entra_na_linha_do_tempo(c: TestClient) -> None:
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    r = c.post(f"/api/pedidos/{protocolo}/comentarios", json={"texto": "Urgente, por favor"})
    assert r.status_code == 201
    primeiro = r.json()["eventos"][0]
    assert (primeiro["tipo"], primeiro["detalhe"], primeiro["usuario"]) == (
        "comentario",
        "Urgente, por favor",
        "Ana Ribeiro",
    )


def test_enviar_cml01_exporta_os_dados_sem_gravar(c: TestClient) -> None:
    from app.api.processos import EXPORTADOR

    protocolo = enviar(c, "CML.01", CML01_LOJA)
    lote = EXPORTADOR.lotes[protocolo]  # simulado: só guarda o que gravaria
    assert {cmd.tabela for cmd in lote} >= {"dbo.EXP_CML01_PEDIDO", "dbo.EXP_CML01_FORMULARIO"}
    form = next(cmd for cmd in lote if cmd.tabela == "dbo.EXP_CML01_FORMULARIO")
    assert ("FilialOrigem", "101") in {(col.nome, col.valor) for col in form.colunas}


def test_consulta_por_procedure_acha_funcionario_pelo_cpf() -> None:
    from app.catalogo.simulado import CatalogoSimulado

    cat = CatalogoSimulado()
    nome = "TIC01_VALIDA_CPF"
    achou = cat.consultar(nome, {"@cpf": "00000000787"})
    assert achou is not None and achou["nome"] == "FELIPE MARTINS CRUZ"
    assert achou["tipo"] == "matriz"
    assert cat.consultar(nome, {"@cpf": "999"}) is None


def test_tarefa_nova_vira_aviso_e_cancelar_tira_a_tarefa(c: TestClient) -> None:
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "bruno.costa")
    avisos = c.get("/api/avisos").json()
    assert avisos["nao_lidos"] == 1
    assert avisos["avisos"][0]["protocolo"] == protocolo
    assert avisos["avisos"][0]["titulo"].startswith("Nova tarefa")
    assert c.post("/api/avisos/lidos").status_code == 204
    assert c.get("/api/avisos").json()["nao_lidos"] == 0
    # quem está com a tarefa não cancela o pedido
    assert not c.get(f"/api/pedidos/{protocolo}").json()["pode_cancelar"]
    r = c.post(f"/api/pedidos/{protocolo}/cancelar", json={"motivo": "x"})
    assert r.status_code == 403

    entrar(c, "ana.ribeiro")
    assert c.get(f"/api/pedidos/{protocolo}").json()["pode_cancelar"]
    assert c.post(f"/api/pedidos/{protocolo}/cancelar", json={"motivo": " "}).status_code == 409
    r = c.post(f"/api/pedidos/{protocolo}/cancelar", json={"motivo": "Abri por engano"})
    assert r.status_code == 200
    pedido = r.json()
    assert (pedido["status"], pedido["situacao"], pedido["pode_cancelar"]) == (
        "cancelada",
        "Cancelada",
        False,
    )
    assert pedido["eventos"][0]["detalhe"] == "Abri por engano"
    assert (
        c.post(f"/api/pedidos/{protocolo}/cancelar", json={"motivo": "de novo"}).status_code == 409
    )

    # a tarefa sai das pendências de quem estava com ela, que recebe um aviso
    entrar(c, "bruno.costa")
    assert c.get("/api/tarefas/minhas").json() == []
    assert c.get("/api/avisos").json()["avisos"][0]["tipo"] == "cancelado"


# ---------- protocolos (suporte dos admins) ----------


def test_suporte_procura_e_mostra_tudo_do_pedido(c: TestClient) -> None:
    ok = enviar(c, "CML.01", CML01_LOJA)
    # a vendedora nova é a que já está no ticket: a procedure (simulada) recusa
    falha = enviar(c, "CML.01", {**CML01_LOJA, "nova_vendedora": "E101"})
    entrar(c, "bruno.costa")
    tarefas = {t["protocolo"]: t for t in c.get("/api/tarefas/minhas").json()}
    for protocolo in (ok, falha):
        t = tarefas[protocolo]
        r = c.post(f"/api/tarefas/{t['id']}/decisao", json={"decisao": "aprovado", "versao": 1})
        assert r.status_code == 200, r.text

    # só admin entra
    assert c.get("/api/admin/protocolos").status_code == 403
    entrar(c, "admin")
    todos = c.get("/api/admin/protocolos").json()
    assert {p["protocolo"] for p in todos} == {ok, falha}
    assert [p["protocolo"] for p in c.get(f"/api/admin/protocolos?busca=%23{falha}").json()] == [
        falha
    ]
    assert len(c.get("/api/admin/protocolos?busca=ana cml01").json()) == 2
    assert c.get("/api/admin/protocolos?busca=ninguem").json() == []
    atencao = c.get("/api/admin/protocolos?filtro=atencao").json()
    assert [p["protocolo"] for p in atencao] == [falha]

    s = c.get(f"/api/admin/protocolos/{falha}").json()
    assert s["pedido"]["status"] == "erro_automacao"
    assert s["alertas"] == []  # o motivo fica só na aba Automações
    x = s["execucoes"][0]
    assert (x["procedure"], x["sucesso"]) == ("CML01_ALTERAR_VENDEDOR_VENDA_NEW", False)
    assert x["parametros"]["@nova_vendedora"] == "E101"
    assert x["parametros"]["@protocolo"] == falha
    campo = next(f for f in s["campos"] if f["id"] == "nova_vendedora")
    assert (campo["bruto"], campo["erro"]) == ("E101", None)
    assert s["tarefas"][0]["decisao"] == "aprovado"
    assert s["atual"] is None

    s = c.get(f"/api/admin/protocolos/{ok}").json()
    assert s["pedido"]["status"] == "concluida"
    assert s["execucoes"][0]["sucesso"] and s["alertas"] == []
    assert c.get("/api/admin/protocolos/999999").status_code == 404


def test_suporte_mostra_com_quem_esta_e_avisa_quando_ninguem_pode_fazer(c: TestClient) -> None:
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "admin")
    s = c.get(f"/api/admin/protocolos/{protocolo}").json()
    assert s["atual"]["titulo"] == "Aprovação Gerência Comercial"
    assert "<bpmn:definitions" in s["bpmn"]
    assert s["estados"]["aprovacao_gerencia"] == "atual"
    assert s["estados"]["alterar_vendedora"] == "pendente"
    assert 'id="aprovacao_gerencia"' in s["bpmn"]
    assert [p["login"] for p in s["atual"]["responsaveis"]] == ["bruno.costa"]
    assert s["alertas"] == []

    # a função ficou sem ninguém antes do pedido chegar na aprovação
    f = c.get("/api/admin/funcoes").json()
    gc = next(x for x in f if x["id"] == "gerencia_comercial")
    assert (
        c.put(
            "/api/admin/funcoes/gerencia_comercial", json={"nome": gc["nome"], "membros": []}
        ).status_code
        == 200
    )
    entrar(c, "ana.ribeiro")
    sem_ninguem = enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "admin")
    s = c.get(f"/api/admin/protocolos/{sem_ninguem}").json()
    assert s["alertas"][0]["nivel"] == "erro"
    assert "sem ninguém" in s["alertas"][0]["titulo"]
    resumo = c.get(f"/api/admin/protocolos?busca={sem_ninguem}").json()[0]
    assert (resumo["com_quem"], resumo["alertas"]) == ("Ninguém", 1)


def test_erro_de_automacao_so_admin_ve_o_motivo(c: TestClient) -> None:
    protocolo = enviar(c, "CML.01", {**CML01_LOJA, "nova_vendedora": "E101"})
    entrar(c, "bruno.costa")
    t = c.get("/api/tarefas/minhas").json()[0]
    c.post(f"/api/tarefas/{t['id']}/decisao", json={"decisao": "aprovado", "versao": 1})

    entrar(c, "ana.ribeiro")
    p = c.get(f"/api/pedidos/{protocolo}").json()
    assert p["situacao"] == "Parado por erro no sistema · a TI está resolvendo"
    # parado, não encerrado: quem pediu ainda pode cancelar
    assert p["concluida_em"] is None and p["pode_cancelar"]
    parado = p["eventos"][0]
    assert parado["tipo"] == "parado" and "TI já foi avisada" in parado["detalhe"]
    assert "E101" not in parado["detalhe"]
    avisos = c.get("/api/avisos").json()["avisos"]
    aviso = next(a for a in avisos if a["tipo"] == "erro")
    assert aviso["titulo"] == f"Pedido #{protocolo} parado" and "E101" not in aviso["texto"]
    assert all("E101" not in a["texto"] for a in avisos)
    assert "motivo_erro" not in p
    erro = next(e for e in p["eventos"] if e["tipo"] == "erro")
    assert erro["detalhe"] is None and "E101" not in erro["titulo"]

    entrar(c, "admin")
    p = c.get(f"/api/pedidos/{protocolo}").json()
    assert p["situacao"] == "Erro de automação"
    assert "motivo_erro" not in p  # o motivo fica só no protocolo
    erro = next(e for e in p["eventos"] if e["tipo"] == "erro")
    assert (erro["titulo"], erro["detalhe"]) == ("Erro no sistema", None)
    assert c.get(f"/api/admin/protocolos?busca={protocolo}").json()[0]["situacao"] == (
        "Erro de automação"
    )


def test_anexo_abre_para_quem_ve_o_pedido(c: TestClient) -> None:
    png = b"\x89PNG\r\n\x1a\nimagem"
    r = c.post("/api/anexos?nome=cupom.png", content=png, headers={"content-type": "image/png"})
    assert r.status_code == 201, r.text
    anexo = r.json()
    assert anexo["tamanho"] == len(png)
    # só imagem e PDF
    ruim = c.post("/api/anexos?nome=x.html", content=b"<b>", headers={"content-type": "text/html"})
    assert ruim.status_code == 415

    protocolo = enviar(c, "CML.01", {**CML01_LOJA, "evidencias": [anexo]})
    lido = c.get(f"/api/pedidos/{protocolo}").json()
    campos = [x for p in lido["dados"] for x in p["campos"] if x.get("anexos")]
    assert campos[0]["anexos"][0]["id"] == anexo["id"]

    entrar(c, "bruno.costa")  # aprova o pedido: vê o anexo
    aberto = c.get(f"/api/anexos/{anexo['id']}")
    assert aberto.status_code == 200 and aberto.content == png
    assert aberto.headers["content-type"] == "image/png"
    assert aberto.headers["content-disposition"].startswith("inline")

    entrar(c, "diego.lima")  # não tem nada com o pedido
    assert c.get(f"/api/anexos/{anexo['id']}").status_code == 404


def test_historico_vira_aviso_e_limpar(c: TestClient) -> None:
    protocolo = enviar(c, "CML.01", CML01_LOJA)
    entrar(c, "bruno.costa")
    tarefa = c.get(f"/api/pedidos/{protocolo}").json()["minha_tarefa"]
    c.post(f"/api/pedidos/{protocolo}/comentarios", json={"texto": "Confere o ticket?"})
    r = c.post(
        f"/api/tarefas/{tarefa['id']}/decisao",
        json={"decisao": "aprovado", "observacao": "Ok", "versao": tarefa["versao"]},
    )
    assert r.status_code == 200
    # quem fez a ação não recebe aviso do que fez
    assert all(a["tipo"] != "historico" for a in c.get("/api/avisos").json()["avisos"])

    entrar(c, "ana.ribeiro")
    avisos = [a for a in c.get("/api/avisos").json()["avisos"] if a["tipo"] == "historico"]
    titulos = [a["titulo"] for a in avisos]
    assert "Comentário" in titulos
    comentario = next(a for a in avisos if a["titulo"] == "Comentário")
    assert "Bruno Costa" in comentario["texto"] and "Confere o ticket?" in comentario["texto"]
    assert len(avisos) >= 2  # o comentário, a aprovação e o que a automação fez depois

    assert c.delete("/api/avisos").status_code == 204
    assert c.get("/api/avisos").json() == {"nao_lidos": 0, "avisos": []}


def test_fila_de_atencao_reexecuta_com_dado_corrigido(c: TestClient) -> None:
    entrar(c, "admin")  # o admin já entrou alguma vez (é quem recebe o aviso)
    protocolo = enviar(c, "CML.01", {**CML01_LOJA, "nova_vendedora": "E101"})
    entrar(c, "bruno.costa")
    t = c.get("/api/tarefas/minhas").json()[0]
    c.post(f"/api/tarefas/{t['id']}/decisao", json={"decisao": "aprovado", "versao": 1})
    assert c.get("/api/admin/atencao").status_code == 403  # só admin

    entrar(c, "admin")
    avisos = c.get("/api/avisos").json()["avisos"]
    assert any(a["tipo"] == "atencao" and a["protocolo"] == protocolo for a in avisos)
    [item] = c.get("/api/admin/atencao").json()
    assert (item["protocolo"], item["tentativas"], item["tipo_erro"]) == (protocolo, 1, "negocio")
    assert item["procedure"] == "CML01_ALTERAR_VENDEDOR_VENDA_NEW" and "E101" in item["erro"]
    campo = next(x for x in item["campos"] if x["id"] == "nova_vendedora")
    assert (campo["parametro"], campo["valor"]) == ("@nova_vendedora", "E101")

    # sem corrigir, falha de novo e continua na fila
    r = c.post(f"/api/admin/atencao/{protocolo}/reexecutar", json={})
    assert r.status_code == 200 and not r.json()["ok"] and "E101" in r.json()["erro"]
    assert c.get("/api/admin/atencao").json()[0]["tentativas"] == 2
    # só os dados que a automação usa
    r = c.post(f"/api/admin/atencao/{protocolo}/reexecutar", json={"correcoes": {"motivo": "x"}})
    assert r.status_code == 422

    r = c.post(
        f"/api/admin/atencao/{protocolo}/reexecutar",
        json={"correcoes": {"nova_vendedora": "E102"}},
    )
    assert r.status_code == 200 and r.json()["ok"], r.text
    assert r.json()["status"] == "concluida"
    assert c.get("/api/admin/atencao").json() == []
    p = c.get(f"/api/pedidos/{protocolo}").json()
    tipos = [e["tipo"] for e in p["eventos"]]
    assert "corrigido" in tipos and "reexecutado" in tipos
    assert all(e["estado"] == "feito" for e in p["etapas"])  # o erro não fica pintado
    r = c.post(f"/api/admin/atencao/{protocolo}/reexecutar", json={})
    assert r.status_code == 409
