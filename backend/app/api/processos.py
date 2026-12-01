"""Workspace: processos que o usuário pode abrir, formulário, listas e envio.

As listas são pedidas pelo CAMPO do formulário (nunca pelo nome da procedure), e no envio
a API recalcula os valores automáticos e confere as escolhas: o navegador não decide nada
que precise de confiança.
"""

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.api.deps import RepoUsuariosDep, UsuarioDep, UsuarioLogado
from app.catalogo.simulado import CatalogoSimulado
from app.construtor.definicao import Processo, TipoEtapa
from app.formularios.esquema import Campo, Formulario, TipoCampo
from app.formularios.validacao import limpar_respostas, validar_respostas
from app.infra.exemplos import processos_exemplo
from app.infra.processos_memoria import RepositorioProcessosMemoria

router = APIRouter(prefix="/api", tags=["workspace"])

_repo = RepositorioProcessosMemoria(processos_exemplo())
_catalogo = CatalogoSimulado()


def get_repo_processos() -> RepositorioProcessosMemoria:
    return _repo


def get_catalogo() -> CatalogoSimulado:
    return _catalogo


RepoDep = Annotated[RepositorioProcessosMemoria, Depends(get_repo_processos)]
CatalogoDep = Annotated[CatalogoSimulado, Depends(get_catalogo)]


class ProcessoResumo(BaseModel):
    codigo: str
    nome: str
    area: str
    descricao: str


class OpcaoLista(BaseModel):
    valor: str
    rotulo: str
    extras: dict[str, Any] = {}


class Envio(BaseModel):
    respostas: dict[str, Any]


class SolicitacaoCriada(BaseModel):
    protocolo: str
    situacao: str
    responsavel: str | None
    prazo_dias_uteis: int | None


class SolicitacaoResumo(BaseModel):
    protocolo: str
    processo: str
    nome_processo: str
    situacao: str
    criada_em: str


def _processo(repo: RepositorioProcessosMemoria, codigo: str) -> Processo:
    p = repo.obter(codigo)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Processo não encontrado")
    return p


def _campo(form: Formulario, campo_id: str) -> Campo:
    for c in form.campos():
        if c.id == campo_id:
            return c
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Campo não encontrado")


def _opcoes(catalogo: CatalogoSimulado, campo: Campo, valores: dict[str, Any]) -> list[OpcaoLista]:
    assert campo.lista is not None
    params = {p: valores.get(c) for p, c in campo.lista.parametros.items()}
    if any(v in (None, "") for v in params.values()):
        return []  # falta preencher o campo de que a lista depende
    linhas = catalogo.listar(campo.lista.procedure, params)
    return [
        OpcaoLista(
            valor=str(linha["id"]),
            rotulo=str(linha["rotulo"]),
            extras={k: v for k, v in linha.items() if k not in ("id", "rotulo")},
        )
        for linha in linhas
    ]


def _valor_sistema(padrao: Any, usuario: UsuarioLogado) -> Any:
    return (
        {
            "$solicitante.nome": usuario.nome,
            "$solicitante.login": usuario.login,
            "$hoje": date.today().isoformat(),
        }.get(padrao, padrao)
        if isinstance(padrao, str)
        else padrao
    )


# ---------- rotas ----------


@router.get("/processos")
def listar_processos(_u: UsuarioDep, repo: RepoDep, q: str = "") -> list[ProcessoResumo]:
    return [
        ProcessoResumo(codigo=p.codigo, nome=p.nome, area=p.area, descricao=p.descricao)
        for p in repo.listar(q)
    ]


@router.get("/processos/{codigo}")
def obter_processo(codigo: str, usuario: UsuarioDep, repo: RepoDep) -> dict[str, Any]:
    p = _processo(repo, codigo)
    dados = p.model_dump(by_alias=True)
    # valores do sistema já resolvidos para a tela
    for passo in dados["formulario"]["passos"]:
        for secao in passo["secoes"]:
            for campo in secao["campos"]:
                campo["padrao"] = _valor_sistema(campo["padrao"], usuario)
    return dados


@router.get("/processos/{codigo}/campos/{campo_id}/opcoes")
def opcoes_do_campo(
    codigo: str,
    campo_id: str,
    request: Request,
    _u: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
) -> list[OpcaoLista]:
    campo = _campo(_processo(repo, codigo).formulario, campo_id)
    if campo.tipo != TipoCampo.LISTA or campo.lista is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Este campo não é uma lista")
    return _opcoes(catalogo, campo, dict(request.query_params))


@router.post("/processos/{codigo}/solicitacoes", status_code=status.HTTP_201_CREATED)
def enviar_solicitacao(
    codigo: str,
    envio: Envio,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
) -> SolicitacaoCriada:
    p = _processo(repo, codigo)
    form = p.formulario
    respostas = dict(envio.respostas)

    # 1. Campos somente leitura: o servidor decide o valor
    for c in form.campos():
        if c.somente_leitura:
            respostas[c.id] = _valor_sistema(c.padrao, usuario)

    # 2. Listas: a escolha precisa existir; os campos automáticos vêm da linha escolhida
    erros: dict[str, str] = {}
    for c in form.campos():
        if c.tipo != TipoCampo.LISTA or c.lista is None or respostas.get(c.id) in (None, ""):
            continue
        linha = next(
            (o for o in _opcoes(catalogo, c, respostas) if o.valor == str(respostas[c.id])), None
        )
        if linha is None:
            erros[c.id] = "Escolha uma opção da lista."
            continue
        for coluna, destino in c.lista.preenche.items():
            respostas[destino] = linha.extras.get(coluna)

    # 3. Regras do formulário (obrigatórios visíveis, tipos, opções)
    erros |= validar_respostas(form, respostas)
    if erros:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, {"campos": erros})

    # 4. Quem recebe o pedido: primeira etapa humana
    etapa = next((e for e in p.etapas if e.tipo in (TipoEtapa.APROVACAO, TipoEtapa.TAREFA)), None)
    responsavel = None
    if etapa and etapa.responsavel and etapa.responsavel.procedure:
        params = {k: respostas.get(v) for k, v in etapa.responsavel.parametros.items()}
        linhas = catalogo.executar(etapa.responsavel.procedure, params)
        logins = [str(linha["login"]) for linha in linhas]
        nomes = {u.login: u.nome for u in usuarios.listar()}
        responsavel = ", ".join(nomes.get(login, login) for login in logins) or None

    s = repo.criar_solicitacao(
        p,
        solicitante=usuario.login,
        dados=limpar_respostas(form, respostas),
        situacao=f"Aguardando {etapa.titulo.lower()}" if etapa else "Concluída",
    )
    return SolicitacaoCriada(
        protocolo=s.protocolo,
        situacao=s.situacao,
        responsavel=responsavel,
        prazo_dias_uteis=etapa.prazo_dias_uteis if etapa else None,
    )


@router.get("/solicitacoes/minhas")
def minhas_solicitacoes(usuario: UsuarioDep, repo: RepoDep) -> list[SolicitacaoResumo]:
    saida = []
    for s in repo.solicitacoes_de(usuario.login):
        p = repo.obter(s.processo)
        saida.append(
            SolicitacaoResumo(
                protocolo=s.protocolo,
                processo=s.processo,
                nome_processo=p.nome if p else s.processo,
                situacao=s.situacao,
                criada_em=s.criada_em.isoformat(),
            )
        )
    return saida
