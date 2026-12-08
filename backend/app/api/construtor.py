"""Construtor de processos (Administração, só DEV): rascunho, verificação e publicação.

Publicar cria uma versão nova e imutável; pedidos abertos terminam na versão em que começaram.
"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, ValidationError

from app.api.deps import SettingsDep, UsuarioLogado, get_repositorio_funcoes, usuario_dev
from app.api.processos import (
    CatalogoDep,
    RepoDep,
    agora_local,
    consultar,
    le_um_valor,
    opcoes,
)
from app.catalogo.simulado import TIPOS_DO_FORMULARIO, CatalogoSimulado, ProcedureNaoLiberada
from app.construtor import pacote as pacote_mod
from app.construtor.bpmn import gerar as gerar_bpmn
from app.construtor.definicao import Posicao, Processo, TipoEtapa
from app.construtor.erros import explicar
from app.construtor.validacao import ProcedureInfo, verificar
from app.exportacao.comandos import DadosPedido, montar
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
    colunas: list[str] = []
    objeto: str = "proc"  # proc, view, tabela ou funcao


class PedidoOpcoes(BaseModel):
    campo: dict[str, Any]  # o campo como está no rascunho (ainda não salvo)
    valores: dict[str, Any] = {}


def _info_catalogo(catalogo: CatalogoSimulado) -> dict[str, ProcedureInfo]:
    return {
        p.nome: ProcedureInfo(
            p.tipo,
            tuple(x for x in p.parametros if x != "@chave_execucao"),
            p.objeto,
            p.colunas,
        )
        for p in catalogo.procedures()
    }


def _problemas(p: Processo, catalogo: CatalogoSimulado) -> list[ProblemaSaida]:
    return [
        ProblemaSaida(onde=x.onde, item=x.item, mensagem=x.mensagem)
        for x in verificar(p, _info_catalogo(catalogo), _funcoes())
    ]


def _funcoes() -> dict[str, int]:
    """Funções cadastradas e quantas pessoas cada uma tem (para a verificação)."""
    return {f.id: len(f.membros) for f in get_repositorio_funcoes().listar()}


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
    if repo.codigo_usado(dados.codigo):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"O código {dados.codigo} era de um processo apagado que tem pedidos no histórico, "
            "por isso não pode ser usado de novo. Escolha outro código."
            if repo.codigo_apagado(dados.codigo)
            else f"Já existe um processo com o código {dados.codigo}. Escolha outro código.",
        )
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
                    "titulo": "Início",
                    "posicao": {"x": 0, "y": 0},
                },
                {"id": "fim", "tipo": "fim", "titulo": "Fim", "posicao": {"x": 0, "y": 280}},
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
        e = explicar(erro.errors(), corpo)
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            {"mensagem": e.mensagem, "onde": e.onde, "item": e.item},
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


class VersaoResumo(BaseModel):
    versao: int
    publicada_em: datetime | None
    publicada_por: str | None
    atual: bool
    pedidos: int
    pedidos_em_andamento: int


ABERTOS = {"em_andamento", "erro_automacao"}


@router.get("/construtor/processos/{codigo}/versoes")
def versoes(codigo: str, repo: RepoDep) -> list[VersaoResumo]:
    todas = repo.versoes(codigo)
    if not todas and repo.rascunho(codigo) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Processo não encontrado")
    publicacoes = {x.versao: x for x in repo.publicacoes(codigo)}
    pedidos = repo.instancias_do_processo(codigo)
    saida = []
    for p in reversed(todas):
        dela = [i for i in pedidos if i.versao_processo == p.versao]
        pub = publicacoes.get(p.versao)
        saida.append(
            VersaoResumo(
                versao=p.versao,
                publicada_em=pub.em if pub else None,
                publicada_por=pub.por if pub else None,
                atual=p is todas[-1],
                pedidos=len(dela),
                pedidos_em_andamento=sum(1 for i in dela if i.status in ABERTOS),
            )
        )
    return saida


@router.get("/construtor/processos/{codigo}/versoes/{versao}")
def ver_versao(codigo: str, versao: int, repo: RepoDep) -> dict[str, Any]:
    p = repo.obter_versao(codigo, versao) if repo.versoes(codigo) else None
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Versão não encontrada")
    return _com_desenho(p).model_dump(by_alias=True)


@router.post("/construtor/processos/{codigo}/versoes/{versao}/restaurar")
def restaurar_versao(codigo: str, versao: int, repo: RepoDep, catalogo: CatalogoDep) -> Rascunho:
    """A versão antiga vira o rascunho (a publicada continua no ar até publicar)."""
    p = repo.obter_versao(codigo, versao) if repo.versoes(codigo) else None
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Versão não encontrada")
    return _saida(repo, repo.salvar_rascunho(_com_desenho(p)), catalogo)


@router.delete(
    "/construtor/processos/{codigo}/versoes/{versao}", status_code=status.HTTP_204_NO_CONTENT
)
def apagar_versao(codigo: str, versao: int, eu: DevDep, repo: RepoDep) -> None:
    """Só sem pedidos (eles terminam na versão em que começaram) e nunca a única."""
    todas = repo.versoes(codigo)
    if not any(p.versao == versao for p in todas):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Versão não encontrada")
    if any(i.versao_processo == versao for i in repo.instancias_do_processo(codigo)):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"A versão {versao} tem pedidos, por isso não pode ser apagada.",
        )
    if len(todas) == 1:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "É a única versão publicada. Para tirar o processo do ar, use Apagar processo.",
        )
    repo.apagar_versao(codigo, versao)


@router.delete("/construtor/processos/{codigo}", status_code=status.HTTP_204_NO_CONTENT)
def apagar(codigo: str, eu: DevDep, repo: RepoDep) -> None:
    """Some do Workspace e do Construtor; os pedidos já feitos continuam consultáveis."""
    if codigo not in repo.codigos():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Processo não encontrado")
    abertos = [i for i in repo.instancias_do_processo(codigo) if i.status in ABERTOS]
    if abertos:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Há {len(abertos)} pedido(s) em andamento deste processo. "
            "Espere terminarem para apagar.",
        )
    repo.excluir(codigo, por=eu.login, em=agora_local())


def _no_catalogo(catalogo: CatalogoSimulado, campo: Campo) -> bool:
    """O objeto do campo existe no catálogo, é de uso do formulário e do tipo escolhido."""
    fonte = campo.lista
    return fonte is not None and any(
        p.nome == fonte.procedure and p.tipo in TIPOS_DO_FORMULARIO and p.objeto == fonte.objeto
        for p in catalogo.procedures()
    )


@router.post("/construtor/processos/{codigo}/rascunho/opcoes")
def opcoes_na_previa(codigo: str, pedido: PedidoOpcoes, catalogo: CatalogoDep) -> list[Any]:
    """Pré-visualização: opções de uma lista ainda não salva (procedure simulada)."""
    try:
        campo = Campo.model_validate(pedido.campo)
    except ValidationError:
        return []
    if campo.tipo != TipoCampo.LISTA or campo.lista is None or le_um_valor(campo):
        return []
    if not _no_catalogo(catalogo, campo):
        return []
    try:
        return [o.model_dump() for o in opcoes(catalogo, campo, pedido.valores)]
    except ProcedureNaoLiberada:  # parâmetro que o objeto não recebe: a verificação avisa
        return []


@router.post("/construtor/processos/{codigo}/rascunho/consulta")
def consulta_na_previa(codigo: str, pedido: PedidoOpcoes, catalogo: CatalogoDep) -> dict[str, Any]:
    """Pré-visualização: roda o botão de consulta de um campo ainda não salvo (simulado)."""
    try:
        campo = Campo.model_validate(pedido.campo)
    except ValidationError:
        return {"encontrado": False, "valores": {}}
    botao = campo.tipo == TipoCampo.CONSULTA and campo.lista is not None
    if not (botao or le_um_valor(campo)) or not _no_catalogo(catalogo, campo):
        return {"encontrado": False, "valores": {}}
    try:
        return consultar(catalogo, campo, pedido.valores).model_dump()
    except ProcedureNaoLiberada:  # parâmetro que o objeto não recebe: a verificação avisa
        return {"encontrado": False, "valores": {}}


class ComandoPrevia(BaseModel):
    tabela: str
    sql: str


@router.post("/construtor/processos/{codigo}/rascunho/exportacao/previa")
def previa_exportacao(codigo: str, processo: dict[str, Any]) -> list[ComandoPrevia]:
    """O SQL que a exportação rodaria para um pedido (com uma linha em cada tabela de itens).

    No protótipo nada é executado: é só para a TI conferir tabelas e colunas.
    """
    try:
        p = Processo.model_validate(processo)
    except ValidationError as erro:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Processo inválido") from erro
    exp = p.exportacao.model_copy(update={"habilitada": True})
    p = p.model_copy(update={"exportacao": exp})
    tabelas = [c.id for c in p.formulario.campos() if c.tipo == TipoCampo.TABELA]
    dados: dict[str, Any] = {t: [{}] for t in tabelas}
    pedido = DadosPedido(f"{codigo}-0001", codigo, agora_local(), "em_andamento", dados)
    return [ComandoPrevia(tabela=c.tabela, sql=c.sql_legivel()) for c in montar(p, pedido)]


@router.get("/catalogo")
def catalogo_procedures(catalogo: CatalogoDep) -> list[ProcedureSaida]:
    return [
        ProcedureSaida(
            nome=p.nome,
            tipo=p.tipo,
            descricao=p.descricao,
            parametros=[x for x in p.parametros if x != "@chave_execucao"],
            colunas=list(p.colunas),
            objeto=p.objeto,
        )
        for p in catalogo.procedures()
    ]


# ---------- levar processo para outro ambiente (homologação → produção) ----------


def _nomes_funcoes() -> dict[str, str]:
    return {f.id: f.nome for f in get_repositorio_funcoes().listar()}


@router.get("/construtor/processos/{codigo}/exportar")
def exportar_processo(
    codigo: str, eu: DevDep, repo: RepoDep, settings: SettingsDep, versao: int | None = None
) -> Response:
    """Arquivo JSON de uma versão publicada (a do ar, se não disser qual)."""
    todas = repo.versoes(codigo)
    if not todas:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Publique o processo antes de exportar: só versões publicadas (testadas) vão para "
            "outro ambiente.",
        )
    p = todas[-1] if versao is None else repo.obter_versao(codigo, versao)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Versão não encontrada")
    pacote = pacote_mod.exportar(
        _com_desenho(p), _nomes_funcoes(), settings.ambiente.value, eu.login, agora_local()
    )
    nome = f"{codigo.replace('.', '')}_v{p.versao}_{settings.ambiente.value}.json"
    return Response(
        pacote.model_dump_json(indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{nome}"'},
    )


class PreviaImportacao(BaseModel):
    codigo: str
    nome: str
    area: str
    ambiente_origem: str
    versao_origem: int
    exportado_em: datetime
    exportado_por: str
    novo: bool  # o processo ainda não existe aqui
    versao_no_ar: int | None
    versao_rascunho: int  # número que o rascunho importado recebe aqui
    substitui_rascunho: bool  # já havia um rascunho aqui, que será trocado
    funcoes_faltando: list[str]
    objetos_faltando: list[str]
    tabelas_exportacao: list[str]
    problemas: list[ProblemaSaida]


def _ler_pacote(
    corpo: dict[str, Any], repo: RepoDep, catalogo: CatalogoSimulado
) -> tuple[pacote_mod.Pacote, pacote_mod.Importado]:
    try:
        pacote = pacote_mod.ler(corpo)
        imp = pacote_mod.importar(pacote, _nomes_funcoes(), (p.nome for p in catalogo.procedures()))
    except pacote_mod.PacoteInvalido as erro:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro)) from erro
    codigo = imp.processo.codigo
    if repo.codigo_apagado(codigo):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"O código {codigo} é de um processo apagado aqui, que tem pedidos no histórico. "
            "Troque o código na origem e exporte de novo.",
        )
    return pacote, imp


@router.post("/construtor/importar/previa")
def previa_importacao(
    corpo: dict[str, Any], repo: RepoDep, catalogo: CatalogoDep
) -> PreviaImportacao:
    """Mostra o que a importação vai fazer, sem gravar nada."""
    pacote, imp = _ler_pacote(corpo, repo, catalogo)
    p = imp.processo
    no_ar = repo.obter(p.codigo)
    return PreviaImportacao(
        codigo=p.codigo,
        nome=p.nome,
        area=p.area,
        ambiente_origem=pacote.origem.ambiente,
        versao_origem=pacote.origem.versao,
        exportado_em=pacote.origem.exportado_em,
        exportado_por=pacote.origem.exportado_por,
        novo=p.codigo not in repo.codigos(),
        versao_no_ar=no_ar.versao if no_ar else None,
        versao_rascunho=(no_ar.versao + 1) if no_ar else 1,
        substitui_rascunho=repo.rascunho(p.codigo) is not None,
        funcoes_faltando=imp.funcoes_faltando,
        objetos_faltando=imp.objetos_faltando,
        tabelas_exportacao=pacote_mod.tabelas_exportacao(p),
        problemas=_problemas(p, catalogo),
    )


@router.post("/construtor/importar")
def importar_processo(corpo: dict[str, Any], repo: RepoDep, catalogo: CatalogoDep) -> Rascunho:
    """O processo do arquivo vira o rascunho daqui; só entra no ar ao publicar."""
    _pacote, imp = _ler_pacote(corpo, repo, catalogo)
    return _saida(repo, repo.salvar_rascunho(_com_desenho(imp.processo)), catalogo)
