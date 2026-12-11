"""Avisos, anexos, e-mails, log de acessos e lojas: o mesmo comportamento na memória e no
banco (SQLite em memória e, com BPM_TESTE_BANCO_URL, PostgreSQL; ver `apoio_banco`)."""

import os
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.infra.acessos import Acesso, LogAcessosMemoria
from app.infra.anexos import AnexosMemoria
from app.infra.avisos import AvisosMemoria
from app.infra.email import CaixaEmails, Destinatario
from app.infra.lojas import LojaNaoEncontrada, RegraLojaViolada, RepositorioLojasMemoria
from app.infra.registros_banco import (
    AnexosSql,
    AvisosSql,
    CaixaEmailsSql,
    LogAcessosSql,
    RepositorioLojasSql,
)
from tests import apoio_banco

LOJAS = [
    {"id": "001", "rotulo": "LOJA CENTRO", "marca": "Marca A"},
    {"id": "002", "rotulo": "LOJA NORTE", "marca": "Marca B"},
]


def _ler() -> list[dict[str, Any]]:
    return LOJAS


@pytest.fixture(
    params=["memoria", "sqlite"] + (["postgres"] if os.environ.get("BPM_TESTE_BANCO_URL") else [])
)
def sessoes(request: pytest.FixtureRequest) -> sessionmaker[Session] | None:
    if request.param == "memoria":
        return None
    return apoio_banco.sqlite() if request.param == "sqlite" else apoio_banco.postgres()


def test_avisos(sessoes: sessionmaker[Session] | None) -> None:
    avisos = AvisosSql(sessoes) if sessoes else AvisosMemoria()
    avisos.registrar("ana", "tarefa", "Tarefa nova", "Aprovar", "510001")
    avisos.registrar("ana", "cancelado", "Cancelado", "Motivo", "510002")
    avisos.registrar("bia", "tarefa", "Outra", "x", "510003")
    assert [a.protocolo for a in avisos.de("ana")] == ["510002", "510001"]  # mais novo antes
    assert avisos.nao_lidos("ana") == 2
    avisos.marcar_lidos("ana")
    assert avisos.nao_lidos("ana") == 0 and avisos.nao_lidos("bia") == 1
    assert all(a.lido for a in avisos.de("ana"))
    avisos.limpar("ana")
    assert avisos.de("ana") == [] and len(avisos.de("bia")) == 1


def test_anexos(sessoes: sessionmaker[Session] | None) -> None:
    anexos = AnexosSql(sessoes) if sessoes else AnexosMemoria()
    conteudo = bytes(range(256)) * 10
    a = anexos.guardar("foto.png", "image/png", conteudo, "ana")
    lido = anexos.obter(a.id)
    assert lido is not None
    assert (lido.nome, lido.tipo, lido.conteudo, lido.enviado_por) == (
        "foto.png",
        "image/png",
        conteudo,
        "ana",
    )
    assert anexos.obter("nao-existe") is None


def test_emails(sessoes: sessionmaker[Session] | None) -> None:
    caixa = CaixaEmailsSql(sessoes) if sessoes else CaixaEmails()
    para = [Destinatario("Ana", "ana@ex.com"), Destinatario("Bia", None)]
    e1 = caixa.novo(para=para, assunto="A", texto="t", protocolo="510001", situacao="enviando")
    e2 = caixa.novo(para=[], assunto="B", texto="t", situacao="sem_destinatario")
    assert e2.id == e1.id + 1
    e1.situacao, e1.erro = "erro", "SMTPException: caiu"
    caixa.atualizar(e1)
    assert [e.assunto for e in caixa.listar()] == ["B", "A"]
    lido = caixa.obter(e1.id)
    assert lido is not None
    assert (lido.para, lido.situacao, lido.erro, lido.protocolo) == (
        para,
        "erro",
        "SMTPException: caiu",
        "510001",
    )


def test_log_de_acessos(sessoes: sessionmaker[Session] | None) -> None:
    log = LogAcessosSql(sessoes, limite=2) if sessoes else LogAcessosMemoria(limite=2)
    for login in ("ana", "bia", "caio"):
        log.registrar(Acesso(login, login.title(), "entrou", "Login de desenvolvimento", None))
    assert [a.login for a in log.listar()] == ["caio", "bia"]  # os mais recentes


def test_log_de_acessos_por_periodo(sessoes: sessionmaker[Session] | None) -> None:
    log = LogAcessosSql(sessoes) if sessoes else LogAcessosMemoria()
    dias = [datetime(2026, 12, d, 12, tzinfo=UTC) for d in (1, 5, 10)]
    for dia, login in zip(dias, ("ana", "bia", "caio"), strict=True):
        log.registrar(Acesso(login, login.title(), "entrou", "Okta", None, dia))
    de, ate = datetime(2026, 12, 2, tzinfo=UTC), datetime(2026, 12, 10, tzinfo=UTC)
    assert [a.login for a in log.listar(de, ate)] == ["bia"]
    assert [a.login for a in log.listar(de=de)] == ["caio", "bia"]
    assert [a.login for a in log.listar(ate=ate)] == ["bia", "ana"]


def test_lojas(sessoes: sessionmaker[Session] | None) -> None:
    def novo() -> RepositorioLojasMemoria:
        return RepositorioLojasSql(sessoes, _ler) if sessoes else RepositorioLojasMemoria(_ler)

    lojas = novo()
    nova = lojas.criar("loja sul", "marca a", "ana")
    assert (nova.id, nova.nome, nova.marca, nova.origem) == ("BPM1", "LOJA SUL", "Marca A", "bpm")
    with pytest.raises(RegraLojaViolada):
        lojas.criar("Loja Sul", "Marca A", "ana")
    lojas.editar("001", "Loja Centro Nova", "Marca B")
    lojas.remover("002")
    if sessoes:
        lojas = novo()  # outra instância lê tudo do banco
    assert [(x.id, x.nome, x.marca) for x in lojas.listar()] == [
        ("BPM1", "LOJA SUL", "Marca A"),
        ("001", "LOJA CENTRO NOVA", "Marca B"),
    ]
    with pytest.raises(LojaNaoEncontrada):
        lojas.remover("002")
    lojas.remover("BPM1")
    assert lojas.criar("Loja Leste", "Marca B", "ana").id == "BPM2"  # o código não volta
