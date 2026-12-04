"""Workspace: processos que o usuário pode abrir, formulário, listas e envio.

As listas são pedidas pelo CAMPO do formulário (nunca pelo nome da procedure), e no envio
a API recalcula os valores automáticos e confere as escolhas: o navegador não decide nada
que precise de confiança.
"""

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel

from app.api import deps
from app.api.deps import RepoFuncoesDep, RepoUsuariosDep, UsuarioDep, UsuarioLogado
from app.catalogo.simulado import CatalogoSimulado
from app.construtor.definicao import Processo
from app.exportacao.comandos import DadosPedido, ExportadorSimulado, montar
from app.formularios.condicoes import valor_por_condicao
from app.formularios.esquema import Campo, Formulario, TipoCampo
from app.formularios.validacao import limpar_respostas, validar_respostas
from app.infra.exemplos import processos_exemplo
from app.infra.funcoes import RepositorioFuncoesMemoria
from app.infra.lojas import RepositorioLojasMemoria
from app.infra.processos_memoria import RepositorioProcessosMemoria
from app.infra.usuarios import RepositorioUsuarios
from app.motor.motor import Instancia, Motor, Tarefa

router = APIRouter(prefix="/api", tags=["workspace"])

_repo = RepositorioProcessosMemoria(processos_exemplo())
_catalogo = CatalogoSimulado()
_lojas = RepositorioLojasMemoria(lambda: _catalogo.listar("GER_LISTA_LOJAS", {}))


def get_repo_processos() -> RepositorioProcessosMemoria:
    return _repo


def get_lojas() -> RepositorioLojasMemoria:
    return _lojas


def get_catalogo() -> CatalogoSimulado:
    return _catalogo


def agora_local() -> datetime:
    return datetime.now().astimezone()


RepoDep = Annotated[RepositorioProcessosMemoria, Depends(get_repo_processos)]
CatalogoDep = Annotated[CatalogoSimulado, Depends(get_catalogo)]
LojasDep = Annotated[RepositorioLojasMemoria, Depends(get_lojas)]


# protótipo: nada é gravado no banco; no MVP vira o executor configurado (ver CLAUDE.md)
EXPORTADOR = ExportadorSimulado()


def exportar_pedido(p: Processo, inst: Instancia) -> None:
    pedido = DadosPedido(inst.protocolo, p.codigo, inst.criada_em, inst.status, inst.dados)
    EXPORTADOR.exportar(inst.protocolo, montar(p, pedido))


def criar_motor(
    repo: RepositorioProcessosMemoria,
    catalogo: CatalogoSimulado,
    usuarios: RepositorioUsuarios | None = None,
    funcoes: RepositorioFuncoesMemoria | None = None,
) -> Motor:
    def gerentes_da_loja(loja: str) -> tuple[str, ...]:
        # quem tem a loja na subfunção (a marca inteira ou a loja avulsa)
        if usuarios is None:
            return ()
        marca = {x.id: x.marca for x in get_lojas().listar()}.get(loja)
        return tuple(
            u.login
            for u in usuarios.listar()
            if u.ativo and (loja in u.lojas or (marca and marca in u.marcas))
        )

    def avisar_tarefa(t: Tarefa, inst: Instancia) -> None:
        p = repo.obter_versao(inst.processo, inst.versao_processo)
        nome = p.nome if p else inst.processo
        for login in t.responsaveis:
            deps.get_avisos().registrar(
                login,
                "tarefa",
                f"Nova tarefa: {t.titulo}",
                f"{nome} · #{inst.protocolo}",
                inst.protocolo,
            )

    def avisar_encerrado(inst: Instancia) -> None:
        deps.get_avisos().registrar(
            inst.solicitante,
            "cancelado",
            f"Pedido #{inst.protocolo} encerrado",
            "Deu um erro no sistema. Abra um chamado com a TI para resolver.",
            inst.protocolo,
        )

    return Motor(
        executor=catalogo,
        relogio=agora_local,
        novo_id_tarefa=repo.novo_id_tarefa,
        gerentes_da_loja=gerentes_da_loja,
        membros_da_funcao=funcoes.membros if funcoes else lambda _f: (),
        ao_mudar=exportar_pedido,
        ao_criar_tarefa=avisar_tarefa,
        ao_encerrar_por_erro=avisar_encerrado,
    )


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


def obter_processo_ou_404(repo: RepositorioProcessosMemoria, codigo: str) -> Processo:
    p = repo.obter(codigo)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Processo não encontrado")
    return p


def _campo(form: Formulario, campo_id: str, coluna: str | None) -> Campo:
    for c in form.campos():
        if c.id == campo_id:
            if coluna is None:
                return c
            for col in c.colunas:
                if col.id == coluna:
                    return col
    raise HTTPException(status.HTTP_404_NOT_FOUND, "Campo não encontrado")


def opcoes(catalogo: CatalogoSimulado, campo: Campo, valores: dict[str, Any]) -> list[OpcaoLista]:
    assert campo.lista is not None
    params = {p: valores.get(c) for p, c in campo.lista.parametros.items()}
    if any(v in (None, "") for v in params.values()):
        return []  # falta preencher o campo de que a lista depende
    return [
        OpcaoLista(
            valor=str(linha["id"]),
            rotulo=str(linha["rotulo"]),
            extras={k: v for k, v in linha.items() if k not in ("id", "rotulo")},
        )
        for linha in catalogo.listar(campo.lista.procedure, params)
    ]


class RespostaConsulta(BaseModel):
    encontrado: bool
    valores: dict[str, Any] = {}  # coluna devolvida -> valor


def consultar(
    catalogo: CatalogoSimulado, campo: Campo, valores: dict[str, Any]
) -> RespostaConsulta:
    """Botão de consulta: roda a procedure com os campos ligados e devolve a primeira linha."""
    assert campo.lista is not None
    params = {p: valores.get(c) for p, c in campo.lista.parametros.items()}
    if any(v in (None, "") for v in params.values()):
        return RespostaConsulta(encontrado=False)
    linha = catalogo.consultar(campo.lista.procedure, params)
    return RespostaConsulta(encontrado=linha is not None, valores=linha or {})


def _valor_sistema(padrao: Any, usuario: UsuarioLogado) -> Any:
    if not isinstance(padrao, str):
        return padrao
    return {
        "$solicitante.nome": usuario.nome,
        "$solicitante.login": usuario.login,
        "$hoje": date.today().isoformat(),
    }.get(padrao, padrao)


def _conferir_listas(
    form: Formulario, respostas: dict[str, Any], catalogo: CatalogoSimulado
) -> dict[str, str]:
    """Escolhas precisam existir na lista; campos automáticos vêm da linha escolhida."""
    erros: dict[str, str] = {}
    for c in form.campos():
        if c.tipo == TipoCampo.CONSULTA and c.lista:
            # o servidor refaz a consulta: os campos que ela preenche não vêm do navegador
            r = consultar(catalogo, c, respostas)
            for coluna, destino in c.lista.preenche.items():
                if r.encontrado:
                    respostas[destino] = r.valores.get(coluna)
            continue
        valor = respostas.get(c.id)
        if c.tipo == TipoCampo.LISTA and c.lista and valor not in (None, ""):
            linha = next((o for o in opcoes(catalogo, c, respostas) if o.valor == str(valor)), None)
            if linha is None:
                erros[c.id] = "Escolha uma opção da lista."
                continue
            for coluna, destino in c.lista.preenche.items():
                respostas[destino] = linha.extras.get(coluna)
        if c.tipo == TipoCampo.TABELA and isinstance(valor, list):
            for col in c.colunas:
                if col.tipo != TipoCampo.LISTA or col.lista is None:
                    continue
                validos = {o.valor for o in opcoes(catalogo, col, respostas)}
                for n, linha_tab in enumerate(valor, start=1):
                    v = linha_tab.get(col.id) if isinstance(linha_tab, dict) else None
                    if v not in (None, "") and str(v) not in validos:
                        erros[c.id] = f"Linha {n}: escolha “{col.rotulo}” da lista."
    return erros


# ---------- rotas ----------


@router.get("/processos")
def listar_processos(_u: UsuarioDep, repo: RepoDep, q: str = "") -> list[ProcessoResumo]:
    return [
        ProcessoResumo(codigo=p.codigo, nome=p.nome, area=p.area, descricao=p.descricao)
        for p in repo.listar(q)
    ]


@router.get("/processos/{codigo}")
def obter_processo(codigo: str, usuario: UsuarioDep, repo: RepoDep) -> dict[str, Any]:
    p = obter_processo_ou_404(repo, codigo)
    dados = p.model_dump(by_alias=True)
    # na ordem do fluxo, para a revisão mostrar as etapas como o pedido vai andar
    dados["etapas"] = [e.model_dump(by_alias=True) for e in p.etapas_em_ordem()]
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
    coluna: str | None = None,
) -> list[OpcaoLista]:
    campo = _campo(obter_processo_ou_404(repo, codigo).formulario, campo_id, coluna)
    if campo.tipo != TipoCampo.LISTA or campo.lista is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Este campo não é uma lista")
    valores = {k: v for k, v in request.query_params.items() if k != "coluna"}
    return opcoes(catalogo, campo, valores)


@router.get("/processos/{codigo}/campos/{campo_id}/consulta")
def consulta_do_campo(
    codigo: str,
    campo_id: str,
    request: Request,
    _u: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
) -> RespostaConsulta:
    campo = _campo(obter_processo_ou_404(repo, codigo).formulario, campo_id, None)
    if campo.tipo != TipoCampo.CONSULTA or campo.lista is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Este campo não é uma consulta")
    return consultar(catalogo, campo, dict(request.query_params))


@router.post("/processos/{codigo}/solicitacoes", status_code=status.HTTP_201_CREATED)
def enviar_solicitacao(
    codigo: str,
    envio: Envio,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
    funcoes: RepoFuncoesDep,
) -> SolicitacaoCriada:
    p = obter_processo_ou_404(repo, codigo)
    form = p.formulario
    respostas = dict(envio.respostas)

    for c in form.campos():  # somente leitura: o servidor decide o valor
        if c.somente_leitura:
            respostas[c.id] = _valor_sistema(c.padrao, usuario)  # sem padrão: vem da lista
    # valor que depende de outra resposta: o servidor refaz a conta (na escolha única,
    # com uma regra atendida só a opção dela aparece na tela, então ela também manda)
    for c in form.campos():
        if c.valores_por_condicao and (c.somente_leitura or c.tipo == TipoCampo.ESCOLHA_UNICA):
            achou, valor = valor_por_condicao(
                [(r.se, r.valor) for r in c.valores_por_condicao], respostas
            )
            if achou:
                respostas[c.id] = valor

    erros = _conferir_listas(form, respostas, catalogo)
    erros |= {k: v for k, v in validar_respostas(form, respostas).items() if k not in erros}
    if erros:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, {"campos": erros})

    inst = repo.nova_instancia(p, usuario.login, limpar_respostas(form, respostas), agora_local())
    criar_motor(repo, catalogo, usuarios, funcoes).iniciar(p, inst)
    return SolicitacaoCriada(protocolo=inst.protocolo)
