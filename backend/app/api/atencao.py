"""Fila de atenção: os pedidos parados por erro de automação.

Quando a procedure de uma automação falha, o pedido não se encerra: fica parado na etapa,
esperando a TI. Aqui os admins veem o erro, os parâmetros enviados e as tentativas, podem
corrigir os dados que a automação usa e reexecutá-la; dando certo, o pedido segue sozinho.
Para desistir, o pedido é cancelado com motivo (a rota de cancelar do pedido).
"""

import re
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.api import emails_pedido
from app.api.deps import RepoFuncoesDep, RepoUsuariosDep, UsuarioDep, usuario_dev
from app.api.pedidos import _nomes, _situacao, _versao_do_pedido, etapa_com_erro
from app.api.processos import CatalogoDep, RepoDep, avisar_historico, criar_motor
from app.api.suporte import _bruto
from app.construtor.definicao import Processo
from app.formularios.esquema import TipoCampo
from app.motor.motor import DecisaoInvalida, Instancia, Status

router = APIRouter(
    prefix="/api/admin/atencao", tags=["atencao"], dependencies=[Depends(usuario_dev)]
)

TipoErro = Literal["negocio", "instabilidade", "outro"]

# timeout, deadlock (1205) e queda de conexão: costuma passar sozinho, vale reexecutar
_INSTABILIDADE = re.compile(r"timeout|tempo limite|deadlock|\b1205\b|conex|connection", re.I)
# erro lançado pela própria procedure (RAISERROR/THROW): é regra de negócio, confira os dados
_NEGOCIO = re.compile(r"Msg 5\d{4}|RAISERROR|THROW", re.I)


class CampoCorrigivel(BaseModel):
    id: str
    rotulo: str
    parametro: str  # o parâmetro da procedure que recebe o campo
    valor: str | None  # o valor gravado no pedido, que é o que vai para a procedure
    tipo: str


class ItemFila(BaseModel):
    protocolo: str
    teste: bool
    processo: str
    nome_processo: str
    solicitante: str
    criada_em: datetime
    etapa: str
    procedure: str | None
    erro: str | None
    tipo_erro: TipoErro
    parametros: dict[str, Any]
    tentativas: int  # quantas vezes a automação desta etapa falhou
    primeira_falha: datetime | None
    ultima_falha: datetime | None
    campos: list[CampoCorrigivel]


class Correcao(BaseModel):
    # campo do pedido → valor novo (só os campos que a automação usa)
    correcoes: dict[str, str] = {}


class Resultado(BaseModel):
    ok: bool  # a automação deu certo e o pedido seguiu
    status: str
    situacao: str
    erro: str | None = None


def tipo_do_erro(erro: str | None) -> TipoErro:
    if erro and _NEGOCIO.search(erro):
        return "negocio"
    if erro and _INSTABILIDADE.search(erro):
        return "instabilidade"
    return "outro"


def _item(inst: Instancia, p: Processo, nomes: dict[str, str]) -> ItemFila:
    etapa_id = etapa_com_erro(inst)
    etapa = p.etapa(etapa_id) if etapa_id else None
    falhas = [x for x in inst.execucoes if x.etapa_id == etapa_id and not x.sucesso]
    ultima = falhas[-1] if falhas else None
    campos = {c.id: c for c in p.formulario.campos()}
    corrigiveis = [
        CampoCorrigivel(
            id=origem,
            rotulo=campos[origem].rotulo,
            parametro=parametro,
            valor=_bruto(inst.dados.get(origem)),
            tipo=campos[origem].tipo.value,
        )
        for parametro, origem in (etapa.parametros.items() if etapa else [])
        # tabela de itens e anexo não se corrigem como texto
        if origem in campos and campos[origem].tipo not in (TipoCampo.TABELA, TipoCampo.ANEXO)
    ]
    return ItemFila(
        protocolo=inst.protocolo,
        teste=inst.teste,
        processo=p.codigo,
        nome_processo=p.nome,
        solicitante=nomes.get(inst.solicitante, inst.solicitante),
        criada_em=inst.criada_em,
        etapa=etapa.titulo if etapa else "Automação",
        procedure=ultima.procedure if ultima else (etapa.procedure if etapa else None),
        erro=ultima.erro if ultima else None,
        tipo_erro=tipo_do_erro(ultima.erro if ultima else None),
        parametros=dict(ultima.parametros) if ultima else {},
        tentativas=len(falhas),
        primeira_falha=falhas[0].em if falhas else None,
        ultima_falha=ultima.em if ultima else None,
        campos=corrigiveis,
    )


@router.get("")
def fila(repo: RepoDep, usuarios: RepoUsuariosDep) -> list[ItemFila]:
    nomes = _nomes(usuarios)
    itens = [
        _item(inst, _versao_do_pedido(repo, inst), nomes)
        for inst in repo.todas_instancias()
        if inst.status == Status.ERRO_AUTOMACAO
    ]
    # os parados há mais tempo primeiro
    return sorted(itens, key=lambda i: i.ultima_falha or i.criada_em)


def _converter(valor: str, tipo: TipoCampo) -> Any:
    valor = valor.strip()
    if tipo == TipoCampo.NUMERO and valor:
        try:
            numero = float(valor.replace(",", "."))
        except ValueError as erro:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"“{valor}” não é um número."
            ) from erro
        return int(numero) if numero.is_integer() else numero
    return valor


@router.post("/{protocolo}/reexecutar")
def reexecutar(
    protocolo: str,
    dados: Correcao,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
    funcoes: RepoFuncoesDep,
) -> Resultado:
    inst = repo.instancia(protocolo.strip().lstrip("#"))
    if inst is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado.")
    p = _versao_do_pedido(repo, inst)
    nomes = _nomes(usuarios)
    permitidos = {c.id: c for c in _item(inst, p, nomes).campos}
    tipos = {c.id: c.tipo for c in p.formulario.campos()}
    fora = set(dados.correcoes) - set(permitidos)
    if fora:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Só os dados que a automação usa podem ser corrigidos aqui: "
            f"{', '.join(sorted(fora))}.",
        )
    correcoes = {c: _converter(v, tipos[c]) for c, v in dados.correcoes.items()}
    antes = len(inst.eventos)
    try:
        criar_motor(repo, catalogo, usuarios, funcoes).reexecutar(p, inst, usuario.login, correcoes)
    except DecisaoInvalida as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    avisar_historico(inst, p.nome, antes, usuario.login, nomes)
    emails_pedido.apos_acao(inst, p.nome, antes, usuarios)
    ok = inst.status != Status.ERRO_AUTOMACAO
    ultima = inst.execucoes[-1] if inst.execucoes else None
    return Resultado(
        ok=ok,
        status=inst.status,
        situacao=_situacao(inst, nomes, admin=True),
        erro=None if ok or ultima is None else ultima.erro,
    )
