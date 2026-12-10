"""A importação do arquivo do protótipo deixa o banco respondendo igual à memória."""

from datetime import UTC, datetime, timedelta

from app.infra.exemplos import processos_exemplo
from app.infra.importar_prototipo import _pedidos, _processos
from app.infra.processos_banco import RepositorioProcessosSql
from app.infra.processos_memoria import EmailSimulado, RepositorioProcessosMemoria
from tests.apoio_banco import sqlite


def _historico() -> RepositorioProcessosMemoria:
    r = RepositorioProcessosMemoria(processos_exemplo())
    t = datetime(2026, 12, 8, 12, tzinfo=UTC)
    cml = r.obter("CML.01")
    assert cml is not None
    r.salvar_rascunho(cml.model_copy(update={"nome": "CML novo"}))
    r.publicar_em_homologacao("CML.01", "admin", t)
    r.pedir_producao("CML.01", "admin", t, ["Nome mudou"])
    r.anotar_email("CML.01", EmailSimulado(["Bruno <b@x>"], "Assunto", "Texto", t))
    r.decidir_envio("CML.01", True, "bruno", t + timedelta(hours=1))
    no_ar = r.obter("CML.01")
    assert no_ar is not None
    r.salvar_rascunho(no_ar.model_copy(update={"descricao": "outra"}))
    r.publicar_em_homologacao("CML.01", "admin", t + timedelta(hours=2))
    r.salvar_rascunho(no_ar.model_copy(update={"descricao": "rascunho"}))
    tic = r.obter("TIC.01")
    assert tic is not None
    r.nova_instancia(tic, "ana", {}, t)
    r.excluir("TIC.01", "admin", t)  # tem pedido: fica reservado
    return r


def _resumo(r: RepositorioProcessosMemoria) -> dict[str, object]:
    resumo: dict[str, object] = {"codigos": sorted(r.codigos())}
    for codigo in ("CML.01", "RHU.01", "TIC.01"):
        h = r.homologacao(codigo)
        rascunho = r.rascunho(codigo)
        resumo[codigo] = (
            [(p.versao, r.rotulo(codigo, p.versao), p.nome) for p in r.versoes(codigo)],
            [(x.versao, x.por) for x in r.publicacoes(codigo)],
            h.versao if h else None,
            (rascunho.versao, rascunho.descricao) if rascunho else None,
            [(e.status, e.rotulo, len(e.emails)) for e in r.envios(codigo)],
            r.codigo_usado(codigo),
            r.codigo_apagado(codigo),
            r.proxima_versao(codigo),
        )
    return resumo


def test_importar_processos_igual_a_memoria() -> None:
    memoria = _historico()
    sessoes = sqlite()
    with sessoes.begin() as s:
        _processos(s, memoria)
        _pedidos(s, memoria)
    banco = RepositorioProcessosSql(sessoes)
    assert _resumo(banco) == _resumo(memoria)
    assert banco._instancias == memoria._instancias
    assert (banco._proximo_protocolo, banco._proxima_tarefa) == (
        memoria._proximo_protocolo,
        memoria._proxima_tarefa,
    )


def test_importar_avisos_anexos_emails_acessos_e_lojas() -> None:
    from app.infra.acessos import Acesso, LogAcessosMemoria
    from app.infra.anexos import AnexosMemoria
    from app.infra.avisos import AvisosMemoria
    from app.infra.email import CaixaEmails, Destinatario
    from app.infra.importar_prototipo import _acessos, _anexos, _avisos, _emails, _lojas
    from app.infra.lojas import RepositorioLojasMemoria
    from app.infra.registros_banco import (
        AnexosSql,
        AvisosSql,
        CaixaEmailsSql,
        LogAcessosSql,
        RepositorioLojasSql,
    )

    def ler() -> list[dict[str, str]]:
        return [
            {"id": "001", "rotulo": "LOJA A", "marca": "M"},
            {"id": "002", "rotulo": "B", "marca": "M"},
        ]

    avisos, anexos, emails = AvisosMemoria(), AnexosMemoria(), CaixaEmails()
    acessos, lojas = LogAcessosMemoria(), RepositorioLojasMemoria(ler)
    avisos.registrar("ana", "tarefa", "T", "x", "510001")
    avisos.registrar("ana", "historico", "H", "y", "510001")
    avisos.marcar_lidos("ana")
    avisos.registrar("ana", "cancelado", "C", "z", "510002")
    arquivo = anexos.guardar("a.pdf", "application/pdf", b"%PDF-1", "ana")
    emails.novo(para=[Destinatario("Ana", "ana@ex.com")], assunto="E1", texto="t")
    emails.novo(para=[], assunto="E2", texto="t", situacao="enviando")
    for login in ("ana", "bia"):
        acessos.registrar(Acesso(login, login, "entrou", "Okta", "10.0.0.1"))
    lojas.criar("Loja X", "M", "ana")
    lojas.criar("Loja Y", "M", "ana")
    lojas.remover("BPM1")
    lojas.editar("001", "Loja A2", "M")
    lojas.remover("002")

    sessoes = sqlite()
    with sessoes.begin() as s:
        _avisos(s, avisos)
        _anexos(s, anexos)
        _emails(s, emails)
        _acessos(s, acessos)
        _lojas(s, lojas)

    b_avisos = AvisosSql(sessoes)
    assert [(a.titulo, a.lido) for a in b_avisos.de("ana")] == [
        (a.titulo, a.lido) for a in avisos.de("ana")
    ]
    b_avisos.registrar("ana", "tarefa", "Novo", "x", "510003")  # o banco segue numerando
    assert b_avisos.de("ana")[0].titulo == "Novo"
    lido = AnexosSql(sessoes).obter(arquivo.id)
    assert lido is not None and lido.conteudo == b"%PDF-1"
    caixa = CaixaEmailsSql(sessoes)
    assert [(e.assunto, e.situacao) for e in caixa.listar()] == [("E2", "erro"), ("E1", "simulado")]
    assert caixa.novo(para=[], assunto="E3", texto="t").id == 3
    assert [a.login for a in LogAcessosSql(sessoes).listar()] == ["bia", "ana"]
    b_lojas = RepositorioLojasSql(sessoes, ler)
    assert [(x.id, x.nome) for x in b_lojas.listar()] == [(x.id, x.nome) for x in lojas.listar()]
    assert b_lojas.criar("Loja Z", "M", "ana").id == "BPM3"
