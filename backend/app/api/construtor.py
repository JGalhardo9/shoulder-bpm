"""Construtor de processos (Administração, só DEV): rascunho, verificação e publicação.

Publicar cria uma versão nova e imutável; pedidos abertos terminam na versão em que começaram.
"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, ValidationError

from app.api.deps import UsuarioLogado, usuario_dev
from app.api.processos import CatalogoDep, RepoDep, agora_local, opcoes
from app.catalogo.simulado import CatalogoSimulado
from app.construtor.bpmn import gerar as gerar_bpmn
from app.construtor.definicao import Posicao, Processo, TipoEtapa
from app.construtor.validacao import ProcedureInfo, verificar
from app.formularios.esquema import Campo, TipoCampo

router = APIRouter(prefix="/api/admin", tags=["construtor"], dependencies=[Depends(usuario_dev)])
DevDep = Annotated[UsuarioLogado, Depends(usuario_dev)]


class ProcessoNoConstrutor(BaseModel):
    codigo: str
    nome: str
    area: str
    versao_publicada: int | None
    publicado_em: datetime | None
    publicado_por: str | None
    tem_rascunho: bool


class NovoProcesso(BaseModel):
    codigo: str = Field(pattern=r"^[A-Z]{2,5}\.\d{2}$")
    nome: str = Field(min_length=3, max_length=120)
    area: str = Field(min_length=1, max_length=60)


class ProblemaSaida(BaseModel):
    onde: str
    item: str | None
    mensagem: str


class Rascunho(BaseModel):
    processo: dict[str, Any]
    problemas: list[ProblemaSaida]
    versao_publicada: int | None


class ProcedureSaida(BaseModel):
    nome: str
    tipo: str
    descricao: str
    parametros: list[str]


class PedidoOpcoes(BaseModel):
    campo: dict[str, Any]  # o campo como está no rascunho (ainda não salvo)
    valores: dict[str, Any] = {}


def _info_catalogo(catalogo: CatalogoSimulado) -> dict[str, ProcedureInfo]:
    return {
        p.nome: ProcedureInfo(p.tipo, tuple(x for x in p.parametros if x != "@chave_execucao"))
        for p in catalogo.procedures()
    }


def _problemas(p: Processo, catalogo: CatalogoSimulado) -> list[ProblemaSaida]:
    return [
        ProblemaSaida(onde=x.onde, item=x.item, mensagem=x.mensagem)
        for x in verificar(p, _info_catalogo(catalogo))
    ]


def _com_desenho(p: Processo) -> Processo:
    """Processos antigos (sem setas nem posições) ganham um desenho em coluna."""
    p = p.model_copy(deep=True)
    if not p.transicoes:
        lineares = [e for e in p.etapas]
        p.transicoes = [
            (a.id, b.id)
            for a, b in zip(lineares, lineares[1:], strict=False)
            if a.tipo not in (TipoEtapa.REGRA, TipoEtapa.FIM)
        ]
    for i, e in enumerate(p.etapas):
        if e.posicao is None:
            e.posicao = Posicao(x=0, y=i * 140)
    if not p.bpmn:
        p.bpmn, p.raias = gerar_bpmn(p)
    return p


def _rascunho_ou_404(repo: RepoDep, codigo: str) -> Processo:
    r = repo.rascunho(codigo)
    if r is not None:
        return r
    publicado = repo.obter(codigo)
    if publicado is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Processo não encontrado")
    # só vira rascunho de verdade quando alguém salvar uma alteração
    return _com_desenho(publicado).model_copy(update={"versao": publicado.versao + 1})


def _saida(repo: RepoDep, p: Processo, catalogo: CatalogoSimulado) -> Rascunho:
    publicado = repo.obter(p.codigo)
    return Rascunho(
        processo=p.model_dump(by_alias=True),
        problemas=_problemas(p, catalogo),
        versao_publicada=publicado.versao if publicado else None,
    )


# ---------- rotas ----------


@router.get("/construtor/processos")
def listar(repo: RepoDep) -> list[ProcessoNoConstrutor]:
    saida = []
    for codigo in sorted(repo.codigos()):
        publicado = repo.obter(codigo)
        base = repo.rascunho(codigo) or publicado
        assert base is not None
        publicacoes = repo.publicacoes(codigo)
        ultima = publicacoes[-1] if publicacoes else None
        saida.append(
            ProcessoNoConstrutor(
                codigo=codigo,
                nome=base.nome,
                area=base.area,
                versao_publicada=publicado.versao if publicado else None,
                publicado_em=ultima.em if ultima else None,
                publicado_por=ultima.por if ultima else None,
                tem_rascunho=repo.rascunho(codigo) is not None,
            )
        )
    return saida


@router.post("/construtor/processos", status_code=status.HTTP_201_CREATED)
def criar(dados: NovoProcesso, repo: RepoDep, catalogo: CatalogoDep) -> Rascunho:
    if dados.codigo in repo.codigos():
        raise HTTPException(status.HTTP_409_CONFLICT, f"Já existe um processo {dados.codigo}.")
    p = Processo.model_validate(
        {
            "codigo": dados.codigo,
            "nome": dados.nome,
            "area": dados.area,
            "formulario": {"passos": [{"titulo": "Solicitação", "secoes": [{"campos": []}]}]},
            "etapas": [
                {
                    "id": "inicio",
                    "tipo": "inicio",
                    "titulo": "Solicitação enviada",
                    "posicao": {"x": 0, "y": 0},
                },
                {"id": "fim", "tipo": "fim", "titulo": "Concluído", "posicao": {"x": 0, "y": 280}},
            ],
            "transicoes": [["inicio", "fim"]],
        }
    )
    p.bpmn, p.raias = gerar_bpmn(p)
    return _saida(repo, repo.salvar_rascunho(p), catalogo)


@router.get("/construtor/processos/{codigo}/rascunho")
def obter_rascunho(codigo: str, repo: RepoDep, catalogo: CatalogoDep) -> Rascunho:
    return _saida(repo, _rascunho_ou_404(repo, codigo), catalogo)


@router.put("/construtor/processos/{codigo}/rascunho")
def salvar_rascunho(
    codigo: str, corpo: dict[str, Any], repo: RepoDep, catalogo: CatalogoDep
) -> Rascunho:
    _rascunho_ou_404(repo, codigo)
    try:
        p = Processo.model_validate({**corpo, "codigo": codigo})
    except ValidationError as erro:
        detalhes = [f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in erro.errors()[:5]]
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Rascunho inválido: " + "; ".join(detalhes)
        ) from erro
    return _saida(repo, repo.salvar_rascunho(p), catalogo)


@router.delete("/construtor/processos/{codigo}/rascunho", status_code=status.HTTP_204_NO_CONTENT)
def descartar_rascunho(codigo: str, repo: RepoDep) -> None:
    if repo.obter(codigo) is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Processo nunca publicado: não há versão para voltar."
        )
    repo.descartar_rascunho(codigo)


@router.post("/construtor/processos/{codigo}/publicar")
def publicar(codigo: str, eu: DevDep, repo: RepoDep, catalogo: CatalogoDep) -> Rascunho:
    p = repo.rascunho(codigo)
    if p is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Não há alterações para publicar.")
    problemas = _problemas(p, catalogo)
    if problemas:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            {
                "mensagem": "Corrija os pontos da verificação antes de publicar.",
                "problemas": [x.model_dump() for x in problemas],
            },
        )
    publicado = repo.publicar(codigo, por=eu.login, em=agora_local())
    return Rascunho(
        processo=publicado.model_dump(by_alias=True),
        problemas=[],
        versao_publicada=publicado.versao,
    )


@router.post("/construtor/processos/{codigo}/rascunho/opcoes")
def opcoes_na_previa(codigo: str, pedido: PedidoOpcoes, catalogo: CatalogoDep) -> list[Any]:
    """Pré-visualização: opções de uma lista ainda não salva (procedure simulada)."""
    try:
        campo = Campo.model_validate(pedido.campo)
    except ValidationError:
        return []
    if campo.tipo != TipoCampo.LISTA or campo.lista is None:
        return []
    if campo.lista.procedure not in {p.nome for p in catalogo.procedures() if p.tipo == "lista"}:
        return []
    return [o.model_dump() for o in opcoes(catalogo, campo, pedido.valores)]


@router.get("/catalogo")
def catalogo_procedures(catalogo: CatalogoDep) -> list[ProcedureSaida]:
    return [
        ProcedureSaida(
            nome=p.nome,
            tipo=p.tipo,
            descricao=p.descricao,
            parametros=[x for x in p.parametros if x != "@chave_execucao"],
        )
        for p in catalogo.procedures()
    ]
