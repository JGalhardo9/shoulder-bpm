"""A importação do arquivo do protótipo deixa o banco respondendo igual à memória."""

from datetime import UTC, datetime, timedelta

from app.infra.exemplos import processos_exemplo
from app.infra.importar_prototipo import _processos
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
    banco = RepositorioProcessosSql(sessoes)
    banco._instancias = memoria._instancias  # os pedidos continuam no arquivo
    assert _resumo(banco) == _resumo(memoria)
