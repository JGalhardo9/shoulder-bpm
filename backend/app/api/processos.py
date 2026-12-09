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
from app.api.deps import (
    RepoFuncoesDep,
    RepoUsuariosDep,
    UsuarioDep,
    UsuarioLogado,
    VerHomologacaoDep,
)
from app.catalogo.simulado import CatalogoSimulado, Linha
from app.construtor.definicao import Processo
from app.exportacao.comandos import DadosPedido, ExportadorSimulado, montar
from app.formularios.condicoes import avaliar, valor_por_condicao
from app.formularios.esquema import Campo, Exibicao, FonteLista, Formulario, TipoCampo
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


# o que já tem aviso próprio (tarefa nova, cancelado, erro) ou foi feito por quem pediu
_SEM_AVISO_DO_HISTORICO = {"tarefa", "cancelado", "erro", "encerrado", "enviado", "devolveu"}
# nesses o detalhe é do usuário (comentário, motivo); nos outros pode ser técnico
_COM_DETALHE = {"comentario", "aprovado", "reprovado"}


def avisar_historico(
    inst: Instancia, nome_processo: str, antes: int, autor: str, nomes: dict[str, str]
) -> None:
    """Cada mensagem nova do histórico (de `antes` em diante) vira aviso no sino de quem está
    no pedido (quem pediu e quem teve tarefa nele), menos de quem fez a ação."""
    envolvidos = {inst.solicitante} | {r for t in inst.tarefas for r in t.responsaveis}
    envolvidos.discard(autor)
    for e in inst.eventos[antes:]:
        if e.tipo in _SEM_AVISO_DO_HISTORICO:
            continue
        texto = f"{nome_processo} · #{inst.protocolo}"
        if e.usuario:
            texto += f" · {nomes.get(e.usuario, e.usuario)}"
        if e.detalhe and e.tipo in _COM_DETALHE:
            texto += f" · {e.detalhe[:140]}"
        for login in sorted(envolvidos):
            deps.get_avisos().registrar(login, "historico", e.titulo, texto, inst.protocolo)


class ProcessoResumo(BaseModel):
    codigo: str
    nome: str
    area: str
    descricao: str
    homologacao: str | None = None  # número da versão em teste (só os admins a veem)


class OpcaoLista(BaseModel):
    valor: str
    rotulo: str
    extras: dict[str, Any] = {}


class Envio(BaseModel):
    respostas: dict[str, Any]


class SolicitacaoCriada(BaseModel):
    protocolo: str


def obter_processo_ou_404(
    repo: RepositorioProcessosMemoria, codigo: str, homologacao: bool = False
) -> Processo:
    """Com `homologacao` (admins, fora do modo produção), a versão em teste no lugar da do ar."""
    p = repo.obter(codigo, homologacao=homologacao)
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


def _ler(catalogo: CatalogoSimulado, fonte: FonteLista, valores: dict[str, Any]) -> list[Linha]:
    """Lê o objeto com os campos ligados (IN, ou o filtro da view/tabela); vazio se falta algum."""
    if fonte.le_parametros:
        params = {p: valores.get(c) for p, c in fonte.parametros.items()}
        if any(v in (None, "") for v in params.values()):
            return []  # falta preencher o campo de que ele depende
        return catalogo.ler(fonte.procedure, fonte.objeto, params)
    filtros = [
        (f.coluna, f.op, valores.get(f.campo) if f.campo else (f.valor or ""))
        for f in fonte.filtros
    ]
    if any(v in (None, "") for _c, _o, v in filtros):
        return []  # o filtro depende de um componente ainda vazio
    return catalogo.ler(fonte.procedure, fonte.objeto, {}, filtros)


def opcoes(catalogo: CatalogoSimulado, campo: Campo, valores: dict[str, Any]) -> list[OpcaoLista]:
    """Opções da lista: a coluna escolhida (sem repetir) ou, sem coluna, as colunas id e rotulo."""
    assert campo.lista is not None
    coluna = campo.lista.coluna
    resultado: list[OpcaoLista] = []
    vistos: set[str] = set()
    for linha in _ler(catalogo, campo.lista, valores):
        valor = linha.get(coluna) if coluna else linha.get("id")
        rotulo = valor if coluna else linha.get("rotulo", valor)
        if valor in (None, "") or str(valor) in vistos:
            continue
        vistos.add(str(valor))
        resultado.append(OpcaoLista(valor=str(valor), rotulo=str(rotulo), extras=dict(linha)))
    return resultado


class RespostaConsulta(BaseModel):
    encontrado: bool
    valores: dict[str, Any] = {}  # coluna devolvida -> valor


def consultar(
    catalogo: CatalogoSimulado, campo: Campo, valores: dict[str, Any]
) -> RespostaConsulta:
    """Botão, texto ou número: lê o objeto com os campos ligados e devolve a primeira linha."""
    assert campo.lista is not None
    linhas = _ler(catalogo, campo.lista, valores)
    return RespostaConsulta(encontrado=bool(linhas), valores=linhas[0] if linhas else {})


def le_um_valor(campo: Campo) -> bool:
    """Objeto de banco de dados que aparece como texto ou número (o valor vem sozinho)."""
    return (
        campo.tipo == TipoCampo.LISTA
        and campo.lista is not None
        and campo.lista.exibicao != Exibicao.LISTA
    )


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
            for coluna, destino in c.lista.saidas.items():
                if r.encontrado:
                    respostas[destino] = r.valores.get(coluna)
            # botão obrigatório (e visível): a pessoa precisa ter apertado
            apertado = respostas.get(c.id) is True
            if c.obrigatorio and not apertado and avaliar(c.mostrar_quando, respostas):
                erros[c.id] = f"Aperte o botão “{c.rotulo}”."
            continue
        if le_um_valor(c):
            # texto ou número lido do banco: o servidor lê de novo. Somente leitura (ou vazio):
            # vale o que o banco devolveu; senão a pessoa pode ter mudado o valor sugerido
            assert c.lista is not None
            r = consultar(catalogo, c, respostas)
            atual = respostas.get(c.id)
            if c.somente_leitura or atual in (None, ""):
                respostas[c.id] = r.valores.get(c.lista.coluna) if c.lista.coluna else None
            elif c.lista.exibicao == Exibicao.NUMERO:
                try:
                    float(str(atual).replace(",", "."))
                except ValueError:
                    erros[c.id] = "Informe um número."
            for coluna, destino in c.lista.saidas.items():
                respostas[destino] = r.valores.get(coluna)
            continue
        valor = respostas.get(c.id)
        if c.tipo == TipoCampo.LISTA and c.lista and valor not in (None, ""):
            linha = next((o for o in opcoes(catalogo, c, respostas) if o.valor == str(valor)), None)
            if linha is None:
                erros[c.id] = "Escolha uma opção da lista."
                continue
            for coluna, destino in c.lista.saidas.items():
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
def listar_processos(
    _u: UsuarioDep, homologacao: VerHomologacaoDep, repo: RepoDep, q: str = ""
) -> list[ProcessoResumo]:
    def em_teste(p: Processo) -> str | None:
        h = repo.homologacao(p.codigo) if homologacao else None
        return repo.rotulo_do_rascunho(p.codigo, h) if h is not None and h is p else None

    return [
        ProcessoResumo(
            codigo=p.codigo,
            nome=p.nome,
            area=p.area,
            descricao=p.descricao,
            homologacao=em_teste(p),
        )
        for p in repo.listar(q, homologacao=homologacao)
    ]


@router.get("/processos/{codigo}")
def obter_processo(
    codigo: str, usuario: UsuarioDep, homologacao: VerHomologacaoDep, repo: RepoDep
) -> dict[str, Any]:
    p = obter_processo_ou_404(repo, codigo, homologacao)
    dados = p.model_dump(by_alias=True)
    # versão em homologação (só admins): a tela mostra o selo; o pedido sai como teste
    dados["homologacao"] = (
        repo.rotulo_do_rascunho(codigo, p) if repo.homologacao(codigo) is p else None
    )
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
    homologacao: VerHomologacaoDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    coluna: str | None = None,
) -> list[OpcaoLista]:
    campo = _campo(obter_processo_ou_404(repo, codigo, homologacao).formulario, campo_id, coluna)
    if campo.tipo != TipoCampo.LISTA or campo.lista is None or le_um_valor(campo):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Este campo não é uma lista")
    valores = {k: v for k, v in request.query_params.items() if k != "coluna"}
    return opcoes(catalogo, campo, valores)


@router.get("/processos/{codigo}/campos/{campo_id}/consulta")
def consulta_do_campo(
    codigo: str,
    campo_id: str,
    request: Request,
    _u: UsuarioDep,
    homologacao: VerHomologacaoDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
) -> RespostaConsulta:
    campo = _campo(obter_processo_ou_404(repo, codigo, homologacao).formulario, campo_id, None)
    if not (campo.tipo == TipoCampo.CONSULTA and campo.lista) and not le_um_valor(campo):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Este campo não é uma consulta")
    return consultar(catalogo, campo, dict(request.query_params))


@router.post("/processos/{codigo}/solicitacoes", status_code=status.HTTP_201_CREATED)
def enviar_solicitacao(
    codigo: str,
    envio: Envio,
    usuario: UsuarioDep,
    homologacao: VerHomologacaoDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
    funcoes: RepoFuncoesDep,
) -> SolicitacaoCriada:
    p = obter_processo_ou_404(repo, codigo, homologacao)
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
