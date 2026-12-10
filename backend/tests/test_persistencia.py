from pathlib import Path

import pytest

from app.infra.avisos import AvisosMemoria
from app.infra.exemplos import funcoes_exemplo, processos_exemplo
from app.infra.funcoes import RepositorioFuncoesMemoria
from app.infra.persistencia import ArquivoDados
from app.infra.processos_memoria import RepositorioProcessosMemoria


def test_guarda_e_le_os_dados_do_prototipo(tmp_path: Path) -> None:
    funcoes = RepositorioFuncoesMemoria(funcoes_exemplo())
    avisos = AvisosMemoria()
    processos = RepositorioProcessosMemoria(processos_exemplo())
    caminho = tmp_path / "dados" / "prototipo.pkl"
    arquivo = ArquivoDados(
        caminho, {"funcoes": lambda: funcoes, "avisos": lambda: avisos, "p": lambda: processos}
    )

    funcoes.criar("Financeiro", ("ana",), por="admin", tem_subfuncao=True)
    avisos.registrar("ana", "tarefa", "Nova tarefa", "texto", "510001")
    arquivo.salvar()
    assert caminho.exists()

    # "reinicia a API": repositórios novos, só com os exemplos
    funcoes2 = RepositorioFuncoesMemoria(funcoes_exemplo())
    avisos2 = AvisosMemoria()
    processos2 = RepositorioProcessosMemoria([])
    lido = ArquivoDados(
        caminho, {"funcoes": lambda: funcoes2, "avisos": lambda: avisos2, "p": lambda: processos2}
    ).carregar()

    assert lido
    financeiro = next(f for f in funcoes2.listar() if f.nome == "Financeiro")
    assert financeiro.tem_subfuncao and financeiro.membros == ("ana",)
    assert avisos2.nao_lidos("ana") == 1
    avisos2.registrar("ana", "tarefa", "Outra", "texto", "510002")
    assert [a.id for a in avisos2.de("ana")] == [2, 1]  # os ids continuam depois do arquivo
    assert {p.codigo for p in processos2.listar()} == {p.codigo for p in processos.listar()}


def test_sem_arquivo_ou_arquivo_estragado_seguem_os_exemplos(tmp_path: Path) -> None:
    funcoes = RepositorioFuncoesMemoria(funcoes_exemplo())
    arquivo = ArquivoDados(tmp_path / "nao_existe.pkl", {"f": lambda: funcoes})
    assert not arquivo.carregar()

    estragado = tmp_path / "estragado.pkl"
    estragado.write_bytes(b"nada disso")
    assert not ArquivoDados(estragado, {"f": lambda: funcoes}).carregar()
    assert len(funcoes.listar()) == len(funcoes_exemplo())


def test_dados_antigos_ganham_campo_novo_com_padrao() -> None:
    """Um campo criado depois de o arquivo ser gravado não quebra a leitura."""
    import pickle

    from app.formularios.esquema import Campo, TipoCampo

    c = Campo(id="cpf", tipo=TipoCampo.TEXTO, rotulo="CPF")
    estado = c.__getstate__()
    del estado["__dict__"]["mascara"]  # como se tivesse sido gravado antes do formato existir
    antigo = Campo.__new__(Campo)
    antigo.__setstate__(estado)
    assert antigo.mascara is None
    assert pickle.loads(pickle.dumps(antigo)).mascara is None


def test_com_banco_o_arquivo_guarda_intacto_o_que_nao_usa(tmp_path: Path) -> None:
    """Banco ligado: usuários e funções saem do arquivo da API, mas ficam guardados nele como
    estavam, para desligar o banco voltar ao que era antes."""
    caminho = tmp_path / "prototipo.pkl"
    funcoes = RepositorioFuncoesMemoria(funcoes_exemplo())
    funcoes.criar("Financeiro", (), por="admin")
    ArquivoDados(caminho, {"funcoes": lambda: funcoes}).salvar()

    avisos = AvisosMemoria()
    com_banco = ArquivoDados(caminho, {"avisos": lambda: avisos})
    com_banco.carregar()
    avisos.registrar("ana", "tarefa", "Nova tarefa", "texto", "510001")
    com_banco.salvar()

    funcoes2 = RepositorioFuncoesMemoria(funcoes_exemplo())
    avisos2 = AvisosMemoria()
    ArquivoDados(caminho, {"funcoes": lambda: funcoes2, "avisos": lambda: avisos2}).carregar()
    assert any(f.nome == "Financeiro" for f in funcoes2.listar())
    assert avisos2.nao_lidos("ana") == 1


def test_com_banco_os_processos_ficam_no_arquivo_como_estavam(tmp_path: Path) -> None:
    """Com o banco, nada dos processos vai para o arquivo (nem os pedidos); o que já estava
    lá fica intacto, para desligar o banco voltar ao de antes."""
    from datetime import UTC, datetime

    from app.infra.processos_banco import RepositorioProcessosSql
    from tests.apoio_banco import sqlite

    caminho = tmp_path / "prototipo.pkl"
    memoria = RepositorioProcessosMemoria(processos_exemplo())
    tic = memoria.obter("TIC.01")
    assert tic is not None
    memoria.salvar_rascunho(tic.model_copy(update={"nome": "Rascunho de antes"}))
    memoria.nova_instancia(tic, "ana", {}, datetime.now(UTC))  # pedido de antes do banco
    ArquivoDados(caminho, {"p": lambda: memoria}).salvar()

    banco = RepositorioProcessosSql(sqlite(), processos_exemplo())
    arquivo = ArquivoDados(caminho, {"p": lambda: banco})
    arquivo.carregar()
    banco.nova_instancia(tic, "bia", {}, datetime.now(UTC))  # este fica só no banco
    arquivo.salvar()

    de_novo = RepositorioProcessosMemoria([])
    ArquivoDados(caminho, {"p": lambda: de_novo}).carregar()
    rascunho = de_novo.rascunho("TIC.01")
    assert rascunho is not None and rascunho.nome == "Rascunho de antes"
    assert [i.solicitante for i in de_novo.todas_instancias()] == ["ana"]


def test_completar_exemplos_com_banco_so_traz_as_pessoas_das_funcoes_novas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app import main
    from app.api import deps, processos
    from app.infra.exemplos import usuarios_exemplo
    from app.infra.usuarios import RepositorioUsuariosMemoria

    # dados de antes do CML.04, e o Diego apagado de propósito
    novas = {"customer_experience", "cx_gerencia"}
    antigos = [u for u in usuarios_exemplo() if u.login not in {"fernanda.alves", "igor.santos"}]
    usuarios = RepositorioUsuariosMemoria([u for u in antigos if u.login != "diego.lima"])
    funcoes = RepositorioFuncoesMemoria([f for f in funcoes_exemplo() if f.id not in novas])
    procs = RepositorioProcessosMemoria([p for p in processos_exemplo() if p.codigo != "CML.04"])
    monkeypatch.setattr(deps, "_repo_usuarios", usuarios)
    monkeypatch.setattr(deps, "_repo_funcoes", funcoes)
    monkeypatch.setattr(processos, "_repo", procs)

    main.completar_exemplos(com_banco=True)

    logins = {u.login for u in usuarios.listar()}
    assert {"fernanda.alves", "igor.santos"} <= logins and "diego.lima" not in logins
    assert novas <= {f.id for f in funcoes.listar()}
    assert procs.obter("CML.04") is not None
