"""Administração › Fontes de dados: o catálogo de procedures, views, tabelas e funções.

A TI vê tudo o que o banco tem (no protótipo, o banco simulado; no MVP, `sys.procedures` e
afins, só leitura), habilita o que o BPM pode usar, diz para que serve, testa e relê os
parâmetros. A decisão fica no schema `bpm_lite` (tabela `ProcedureCatalogo`).
"""

import time
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.deps import UsuarioDep, usuario_dev
from app.api.processos import CatalogoDep, RepoDep
from app.catalogo.fontes import (
    USOS_DO_OBJETO,
    ItemCatalogo,
    agora,
    eh_copia,
    prefixo,
    prefixos_parecidos,
)
from app.catalogo.simulado import ErroDaProcedure, ProcedureNaoLiberada, ProcedureSimulada
from app.infra.processos_memoria import RepositorioProcessosMemoria

router = APIRouter(
    prefix="/api/admin/fontes", tags=["fontes de dados"], dependencies=[Depends(usuario_dev)]
)


class ProcessoUso(BaseModel):
    codigo: str
    nome: str


class ObjetoSaida(BaseModel):
    nome: str
    objeto: str  # proc, view, tabela ou funcao
    tipo: str  # uso: lista, consulta, acao ou responsavel
    usos: list[str]  # usos possíveis para este tipo de objeto
    descricao: str
    parametros: list[str]
    colunas: list[str]
    habilitada: bool
    copia: bool  # cópia de backup ou teste (oculta por padrão)
    prefixo: str | None
    alterado_por: str | None
    alterado_em: datetime | None
    usado_em: list[ProcessoUso]


class FontesSaida(BaseModel):
    lido_em: datetime | None
    objetos: list[ObjetoSaida]
    processos: list[ProcessoUso]  # os processos do BPM (para dar nome aos grupos por prefixo)
    prefixos_parecidos: list[tuple[str, str]]


class Alteracao(BaseModel):
    habilitada: bool | None = None
    tipo: str | None = None
    descricao: str | None = Field(default=None, max_length=300)


class Mudanca(BaseModel):
    nome: str
    parametros_antes: list[str]
    parametros_depois: list[str]
    colunas_antes: list[str]
    colunas_depois: list[str]
    usado_em: list[ProcessoUso]


class AtualizacaoSaida(BaseModel):
    lido_em: datetime
    lidos: int
    mudancas: list[Mudanca]


class PedidoTeste(BaseModel):
    parametros: dict[str, Any] = {}


class TesteSaida(BaseModel):
    ok: bool
    linhas: list[dict[str, Any]]
    colunas: list[str]
    duracao_ms: int
    erro: str | None = None


def _sem_chave(nomes: tuple[str, ...]) -> list[str]:
    return [x for x in nomes if x != "@chave_execucao"]


def usos_por_objeto(
    repo: RepositorioProcessosMemoria, nomes: list[str]
) -> dict[str, list[ProcessoUso]]:
    """Em que processos cada nome aparece (versão no ar, homologação ou rascunho)."""
    textos: list[tuple[ProcessoUso, str]] = []
    for codigo in sorted(repo.codigos()):
        versoes = [repo.obter(codigo), repo.homologacao(codigo), repo.rascunho(codigo)]
        presentes = [v for v in versoes if v is not None]
        if presentes:
            uso = ProcessoUso(codigo=codigo, nome=presentes[0].nome)
            textos.append((uso, " ".join(v.model_dump_json() for v in presentes)))
    return {n: [u for u, texto in textos if f'"{n}"' in texto] for n in nomes}


def _saida(
    obj: ProcedureSimulada, item: ItemCatalogo, usos: dict[str, list[ProcessoUso]]
) -> ObjetoSaida:
    return ObjetoSaida(
        nome=obj.nome,
        objeto=obj.objeto,
        tipo=item.tipo,
        usos=list(USOS_DO_OBJETO.get(obj.objeto, ())),
        descricao=item.descricao,
        parametros=_sem_chave(obj.parametros),
        colunas=list(obj.colunas),
        habilitada=item.habilitada,
        copia=eh_copia(obj.nome),
        prefixo=prefixo(obj.nome),
        alterado_por=item.alterado_por,
        alterado_em=item.alterado_em,
        usado_em=usos[obj.nome],
    )


@router.get("")
def listar(catalogo: CatalogoDep, repo: RepoDep) -> FontesSaida:
    itens = catalogo.itens()
    usos = usos_por_objeto(repo, [o.nome for o, _i in itens])
    lidos = [i.lido_em for _o, i in itens if i.lido_em is not None]
    todos: list[ProcessoUso] = []
    for codigo in sorted(repo.codigos()):
        p = repo.obter(codigo) or repo.rascunho(codigo)
        if p is not None:
            todos.append(ProcessoUso(codigo=codigo, nome=p.nome))
    return FontesSaida(
        lido_em=max(lidos) if lidos else None,
        processos=todos,
        objetos=[_saida(o, i, usos) for o, i in itens],
        prefixos_parecidos=prefixos_parecidos(o.nome for o, _i in itens),
    )


def _objeto(catalogo: CatalogoDep, nome: str) -> tuple[ProcedureSimulada, ItemCatalogo]:
    for obj, item in catalogo.itens():
        if obj.nome == nome:
            return obj, item
    raise HTTPException(status.HTTP_404_NOT_FOUND, f"{nome} não existe no banco.")


@router.put("/{nome}")
def alterar(
    nome: str, dados: Alteracao, catalogo: CatalogoDep, repo: RepoDep, usuario: UsuarioDep
) -> ObjetoSaida:
    obj, item = _objeto(catalogo, nome)
    tipo = dados.tipo if dados.tipo is not None else item.tipo
    if tipo not in USOS_DO_OBJETO.get(obj.objeto, ()):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Esse uso não serve para este tipo de objeto."
        )
    descricao = item.descricao if dados.descricao is None else " ".join(dados.descricao.split())
    novo = ItemCatalogo(
        nome=obj.nome,
        habilitada=item.habilitada if dados.habilitada is None else dados.habilitada,
        tipo=tipo,
        descricao=descricao or obj.descricao,
        parametros=item.parametros,
        colunas=item.colunas,
        alterado_por=usuario.login,
        alterado_em=agora(),
        lido_em=item.lido_em,
    )
    catalogo.config.salvar(novo)
    return _saida(obj, novo, usos_por_objeto(repo, [obj.nome]))


@router.post("/atualizar")
def atualizar(catalogo: CatalogoDep, repo: RepoDep) -> AtualizacaoSaida:
    """Relê os parâmetros e colunas de tudo e diz o que mudou desde a última leitura (com os
    processos que usam o que mudou, para a TI conferir)."""
    em = agora()
    itens = catalogo.itens()
    usos = usos_por_objeto(repo, [o.nome for o, _i in itens])
    mudancas: list[Mudanca] = []
    novos: list[ItemCatalogo] = []
    for obj, item in itens:
        lido_antes = item.lido_em is not None
        if lido_antes and (item.parametros, item.colunas) != (obj.parametros, obj.colunas):
            mudancas.append(
                Mudanca(
                    nome=obj.nome,
                    parametros_antes=_sem_chave(item.parametros),
                    parametros_depois=_sem_chave(obj.parametros),
                    colunas_antes=list(item.colunas),
                    colunas_depois=list(obj.colunas),
                    usado_em=usos[obj.nome],
                )
            )
        novos.append(
            ItemCatalogo(
                nome=obj.nome,
                habilitada=item.habilitada,
                tipo=item.tipo,
                descricao=item.descricao,
                parametros=obj.parametros,
                colunas=obj.colunas,
                alterado_por=item.alterado_por,
                alterado_em=item.alterado_em,
                lido_em=em,
            )
        )
    catalogo.config.salvar_varios(novos)
    return AtualizacaoSaida(lido_em=em, lidos=len(novos), mudancas=mudancas)


@router.post("/{nome}/testar")
def testar(nome: str, dados: PedidoTeste, catalogo: CatalogoDep) -> TesteSaida:
    obj, item = _objeto(catalogo, nome)
    if item.tipo not in ("lista", "consulta"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Só listas e retornos de botão são testados aqui: esta procedure grava dados "
            "ou resolve responsáveis e roda no fluxo do pedido.",
        )
    parametros = {k: v for k, v in dados.parametros.items() if v not in (None, "")}
    inicio = time.perf_counter()
    try:
        linhas = catalogo.testar(nome, parametros)
        erro = None
    except (ErroDaProcedure, ProcedureNaoLiberada) as e:
        linhas, erro = [], str(e)
    duracao = round((time.perf_counter() - inicio) * 1000)
    colunas = list(obj.colunas) or sorted({c for linha in linhas for c in linha})
    return TesteSaida(
        ok=erro is None, linhas=linhas[:200], colunas=colunas, duracao_ms=duracao, erro=erro
    )
