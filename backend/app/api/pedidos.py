"""Minhas tarefas, decisão e acompanhamento dos pedidos (linha do tempo e comentários)."""

from datetime import date, datetime
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from app.api.deps import (
    AnexosDep,
    AvisosDep,
    RepoFuncoesDep,
    RepoUsuariosDep,
    UsuarioDep,
    UsuarioLogado,
)
from app.api.processos import (
    CatalogoDep,
    RepoDep,
    agora_local,
    avisar_historico,
    criar_motor,
    opcoes,
)
from app.catalogo.simulado import CatalogoSimulado
from app.construtor.definicao import Processo, TipoEtapa
from app.formularios.esquema import Campo, Exibicao, TipoCampo
from app.formularios.validacao import campos_visiveis
from app.infra.anexos import LIMITE_BYTES
from app.motor.motor import (
    DecisaoInvalida,
    Evento,
    Instancia,
    Status,
    Tarefa,
    TarefaJaConcluida,
    TarefaPegada,
)

router = APIRouter(prefix="/api", tags=["pedidos"])

SITUACAO = {
    Status.CONCLUIDA: "Concluída",
    Status.REPROVADA: "Reprovada",
    Status.ERRO_AUTOMACAO: "Encerrado por erro no sistema",
    Status.CANCELADA: "Cancelada",
}


# ---------- modelos de saída ----------


class TarefaResumo(BaseModel):
    id: int
    titulo: str
    protocolo: str
    processo: str
    nome_processo: str
    solicitante: str
    criada_em: datetime
    prazo: date | None
    atrasada: bool
    vence_hoje: bool
    versao: int
    # função com várias pessoas: precisa pegar antes de decidir
    compartilhada: bool = False
    pegada_por: str | None = None  # nome de quem pegou
    pegada_por_mim: bool = False
    pegada_em: datetime | None = None


class PedidoResumo(BaseModel):
    protocolo: str
    processo: str
    nome_processo: str
    status: str
    situacao: str
    criada_em: datetime
    etapas_total: int
    etapas_feitas: int


class EtapaLinha(BaseModel):
    id: str
    titulo: str
    tipo: str
    estado: str  # feito, atual, pendente, cancelado, erro
    responsavel: str | None
    prazo: date | None
    concluida_por: str | None
    concluida_em: datetime | None


class EventoSaida(BaseModel):
    em: datetime
    tipo: str
    titulo: str
    detalhe: str | None
    usuario: str | None


class AnexoLido(BaseModel):
    id: str | None  # None: anexo antigo, de quando só o nome era guardado
    nome: str
    tamanho: int = 0
    tipo: str = ""  # image/png, application/pdf…


class CampoLido(BaseModel):
    rotulo: str
    valor: str
    linhas: list[dict[str, str]] | None = None  # tabelas
    anexos: list[AnexoLido] | None = None  # anexos (para abrir o arquivo)


class PassoLido(BaseModel):
    titulo: str
    campos: list[CampoLido]


class TarefaAberta(BaseModel):
    id: int
    titulo: str
    tipo: str
    versao: int
    compartilhada: bool = False
    pegada_por: str | None = None  # nome de quem pegou
    pegada_por_mim: bool = False
    pegada_em: datetime | None = None


class Pedido(BaseModel):
    protocolo: str
    processo: str
    nome_processo: str
    status: str
    situacao: str
    solicitante: str
    criada_em: datetime
    concluida_em: datetime | None
    etapas: list[EtapaLinha]
    eventos: list[EventoSaida]
    dados: list[PassoLido]
    minha_tarefa: TarefaAberta | None
    pode_cancelar: bool = False  # quem pediu (ou um admin), enquanto o pedido está aberto
    # admin: a tarefa aberta está pegada por alguém e pode ser liberada para a função
    liberar: TarefaAberta | None = None


class Cancelamento(BaseModel):
    motivo: str = Field(min_length=1, max_length=2000)


class AvisoSaida(BaseModel):
    id: int
    tipo: str
    titulo: str
    texto: str
    protocolo: str
    em: datetime
    lido: bool


class Avisos(BaseModel):
    nao_lidos: int
    avisos: list[AvisoSaida]


class Decisao(BaseModel):
    decisao: str
    observacao: str | None = Field(default=None, max_length=2000)
    versao: int


class VersaoLida(BaseModel):
    versao: int


class NovoComentario(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


# ---------- apoio ----------


def _nomes(usuarios: RepoUsuariosDep) -> dict[str, str]:
    return {u.login: u.nome for u in usuarios.listar()}


def _texto(campo: Campo, valor: Any, dados: dict[str, Any], catalogo: CatalogoSimulado) -> str:
    if valor in (None, "", []):
        return "—"
    if campo.tipo == TipoCampo.LISTA and campo.lista and campo.lista.exibicao == Exibicao.LISTA:
        rotulos = {o.valor: o.rotulo for o in opcoes(catalogo, campo, dados)}
        return rotulos.get(str(valor), str(valor))
    if campo.tipo in (TipoCampo.ESCOLHA_UNICA, TipoCampo.ESCOLHA_MULTIPLA):
        rotulos = {o.valor: o.rotulo for o in campo.opcoes}
        itens = valor if isinstance(valor, list) else [valor]
        return ", ".join(rotulos.get(str(v), str(v)) for v in itens)
    if campo.tipo == TipoCampo.DATA and isinstance(valor, str):
        return "/".join(reversed(valor.split("-")))
    if campo.tipo == TipoCampo.ANEXO and isinstance(valor, list):
        return ", ".join(str(a.get("nome")) for a in valor if isinstance(a, dict))
    if campo.tipo == TipoCampo.TABELA and isinstance(valor, list):
        return f"{len(valor)} linha{'s' if len(valor) != 1 else ''}"
    return str(valor)


def _anexos_lidos(valor: Any) -> list[AnexoLido]:
    if not isinstance(valor, list):
        return []
    return [
        AnexoLido(
            id=a.get("id") if isinstance(a.get("id"), str) else None,
            nome=str(a.get("nome")),
            tamanho=a.get("tamanho") if isinstance(a.get("tamanho"), int) else 0,
            tipo=a.get("tipo") if isinstance(a.get("tipo"), str) else "",
        )
        for a in valor
        if isinstance(a, dict)
    ]


def _cita_anexo(valor: Any, anexo_id: str) -> bool:
    """O anexo aparece nos dados do pedido (num campo ou numa linha de tabela)?"""
    if isinstance(valor, dict):
        return valor.get("id") == anexo_id or any(_cita_anexo(v, anexo_id) for v in valor.values())
    if isinstance(valor, list):
        return any(_cita_anexo(v, anexo_id) for v in valor)
    return False


def _dados_legiveis(p: Processo, inst: Instancia, catalogo: CatalogoSimulado) -> list[PassoLido]:
    visiveis = {c.id for c in campos_visiveis(p.formulario, inst.dados)}
    saida = []
    for passo in p.formulario.passos:
        campos = []
        for c in passo.campos():
            if c.id not in visiveis or c.tipo == TipoCampo.INFORMATIVO:
                continue
            valor = inst.dados.get(c.id)
            linhas = None
            if c.tipo == TipoCampo.TABELA and isinstance(valor, list):
                linhas = [
                    {
                        col.rotulo: _texto(col, lin.get(col.id), inst.dados, catalogo)
                        for col in c.colunas
                    }
                    for lin in valor
                    if isinstance(lin, dict)
                ]
            campos.append(
                CampoLido(
                    rotulo=c.rotulo,
                    valor=_texto(c, valor, inst.dados, catalogo),
                    linhas=linhas,
                    anexos=_anexos_lidos(valor) if c.tipo == TipoCampo.ANEXO else None,
                )
            )
        if campos:
            saida.append(PassoLido(titulo=passo.titulo, campos=campos))
    return saida


def _etapas(p: Processo, inst: Instancia, nomes: dict[str, str]) -> list[EtapaLinha]:
    passou = {e.etapa_id for e in inst.eventos if e.etapa_id}
    com_erro = {e.etapa_id for e in inst.eventos if e.tipo == "erro"}
    tarefas = {t.etapa_id: t for t in inst.tarefas}
    saida = []
    for etapa in p.etapas_em_ordem():
        if etapa.tipo in (TipoEtapa.INICIO, TipoEtapa.REGRA, TipoEtapa.AVISO):
            continue
        t = tarefas.get(etapa.id)
        if etapa.id in com_erro:
            estado = "erro"
        elif etapa.id == inst.etapa_atual:
            estado = "atual"
        elif (
            (t and t.status == "concluida")
            or (etapa.id in passou and etapa.tipo == TipoEtapa.AUTOMACAO)
            or etapa.tipo == TipoEtapa.FIM
            and inst.status == Status.CONCLUIDA
        ):
            estado = "feito"
        elif inst.status != Status.EM_ANDAMENTO:
            estado = "cancelado"
        else:
            estado = "pendente"
        responsavel: str | None
        if t and t.status == "aberta" and t.pegada_por:
            responsavel = f"{nomes.get(t.pegada_por, t.pegada_por)} (pegou)"
        elif t:
            responsavel = ", ".join(nomes.get(r, r) for r in t.responsaveis) or None
        elif etapa.tipo == TipoEtapa.AUTOMACAO:
            responsavel = "Sistema (automático)"
        else:
            responsavel = etapa.responsavel.descricao if etapa.responsavel else None
        saida.append(
            EtapaLinha(
                id=etapa.id,
                titulo=etapa.titulo,
                tipo=etapa.tipo.value,
                estado=estado,
                responsavel=responsavel,
                prazo=t.prazo if t else None,
                concluida_por=nomes.get(t.concluida_por, t.concluida_por)
                if t and t.concluida_por
                else None,
                concluida_em=t.concluida_em if t else None,
            )
        )
    return saida


def _situacao(inst: Instancia, nomes: dict[str, str], admin: bool = False) -> str:
    if admin and inst.status == Status.ERRO_AUTOMACAO:
        return "Erro de automação"
    if inst.status in SITUACAO:
        return SITUACAO[inst.status]
    t = inst.tarefa_aberta()
    if t is None:
        return "Em andamento"
    quem = ", ".join(nomes.get(r, r) for r in t.com_quem())
    prazo = f" · até {t.prazo.strftime('%d/%m')}" if t.prazo else ""
    return f"Aguardando {t.titulo.lower()} · com {quem}{prazo}"


def _pode_cancelar(inst: Instancia, usuario: UsuarioLogado) -> bool:
    aberto = inst.status == Status.EM_ANDAMENTO
    return aberto and (usuario.login == inst.solicitante or usuario.eh_dev)


def _pode_ver(inst: Instancia, usuario: UsuarioLogado) -> bool:
    envolvidos = {inst.solicitante} | {r for t in inst.tarefas for r in t.responsaveis}
    return usuario.eh_dev or usuario.login in envolvidos


def _pedido(
    inst: Instancia,
    p: Processo,
    usuario: UsuarioLogado,
    nomes: dict[str, str],
    catalogo: CatalogoSimulado,
) -> Pedido:
    aberta = inst.tarefa_aberta()
    resumo = _tarefa_aberta(aberta, p, usuario, nomes) if aberta else None
    minha = resumo if aberta and usuario.login in aberta.responsaveis else None
    liberar = (
        resumo
        if aberta and usuario.eh_dev and aberta.pegada_por and aberta.pegada_por != usuario.login
        else None
    )
    return Pedido(
        protocolo=inst.protocolo,
        processo=p.codigo,
        nome_processo=p.nome,
        status=inst.status,
        situacao=_situacao(inst, nomes, usuario.eh_dev),
        solicitante=nomes.get(inst.solicitante, inst.solicitante),
        criada_em=inst.criada_em,
        concluida_em=inst.concluida_em,
        etapas=_etapas(p, inst, nomes),
        eventos=[_evento(e, nomes) for e in reversed(inst.eventos)],
        dados=_dados_legiveis(p, inst, catalogo),
        minha_tarefa=minha,
        pode_cancelar=_pode_cancelar(inst, usuario),
        liberar=liberar,
    )


def _tarefa_aberta(
    t: Tarefa, p: Processo, usuario: UsuarioLogado, nomes: dict[str, str]
) -> TarefaAberta:
    return TarefaAberta(
        id=t.id,
        titulo=t.titulo,
        tipo=next(e.tipo.value for e in p.etapas if e.id == t.etapa_id),
        versao=t.versao,
        compartilhada=t.compartilhada,
        pegada_por=nomes.get(t.pegada_por, t.pegada_por) if t.pegada_por else None,
        pegada_por_mim=t.pegada_por == usuario.login,
        pegada_em=t.pegada_em,
    )


def _ja_pegou(erro: TarefaPegada, nomes: dict[str, str]) -> HTTPException:
    quem = nomes.get(erro.login, erro.login)
    return HTTPException(status.HTTP_409_CONFLICT, f"{quem} já pegou esta tarefa.")


def _evento(e: Evento, nomes: dict[str, str]) -> EventoSaida:
    """No histórico o erro aparece só como "Erro no sistema", para todos.

    O motivo técnico fica só na aba Automações do protocolo (Administração).
    """
    if e.tipo == "erro":
        return EventoSaida(
            em=e.em,
            tipo=e.tipo,
            titulo="Erro no sistema",
            detalhe=None,
            usuario=None,
        )
    return EventoSaida(
        em=e.em,
        tipo=e.tipo,
        titulo=e.titulo,
        detalhe=e.detalhe,
        usuario=nomes.get(e.usuario, e.usuario) if e.usuario else None,
    )


def _instancia_visivel(repo: RepoDep, protocolo: str, usuario: UsuarioLogado) -> Instancia:
    inst = repo.instancia(protocolo)
    if inst is None or not _pode_ver(inst, usuario):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Pedido não encontrado")
    return inst


def _versao_do_pedido(repo: RepoDep, inst: Instancia) -> Processo:
    """O pedido termina na versão em que começou, mesmo que outra tenha sido publicada."""
    p = repo.obter_versao(inst.processo, inst.versao_processo)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Versão do processo não encontrada")
    return p


# ---------- rotas ----------


@router.get("/tarefas/minhas")
def minhas_tarefas(
    usuario: UsuarioDep, repo: RepoDep, usuarios: RepoUsuariosDep
) -> list[TarefaResumo]:
    nomes = _nomes(usuarios)
    hoje = agora_local().date()
    saida = []
    for t, inst in repo.tarefas_abertas_de(usuario.login):
        p = repo.obter_versao(inst.processo, inst.versao_processo)
        saida.append(
            TarefaResumo(
                id=t.id,
                titulo=t.titulo,
                protocolo=inst.protocolo,
                processo=inst.processo,
                nome_processo=p.nome if p else inst.processo,
                solicitante=nomes.get(inst.solicitante, inst.solicitante),
                criada_em=t.criada_em,
                prazo=t.prazo,
                atrasada=bool(t.prazo and t.prazo < hoje),
                vence_hoje=t.prazo == hoje,
                versao=t.versao,
                compartilhada=t.compartilhada,
                pegada_por=nomes.get(t.pegada_por, t.pegada_por) if t.pegada_por else None,
                pegada_por_mim=t.pegada_por == usuario.login,
                pegada_em=t.pegada_em,
            )
        )
    # atrasadas primeiro, depois por prazo; sem prazo por último
    return sorted(saida, key=lambda t: (t.prazo is None, t.prazo or date.max, t.criada_em))


@router.post("/tarefas/{tarefa_id}/decisao")
def decidir(
    tarefa_id: int,
    dados: Decisao,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
    funcoes: RepoFuncoesDep,
) -> Pedido:
    achado = repo.tarefa(tarefa_id)
    if achado is None or usuario.login not in achado[0].responsaveis:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarefa não encontrada")
    _t, inst = achado
    p = _versao_do_pedido(repo, inst)
    antes = len(inst.eventos)
    try:
        criar_motor(repo, catalogo, usuarios, funcoes).decidir(
            p, inst, tarefa_id, dados.decisao, dados.observacao, usuario.login, dados.versao
        )
    except TarefaJaConcluida as erro:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta tarefa já foi concluída por outra pessoa."
        ) from erro
    except TarefaPegada as erro:
        raise _ja_pegou(erro, _nomes(usuarios)) from erro
    except DecisaoInvalida as erro:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro)) from erro
    avisar_historico(inst, p.nome, antes, usuario.login, _nomes(usuarios))
    return _pedido(inst, p, usuario, _nomes(usuarios), catalogo)


@router.post("/tarefas/{tarefa_id}/pegar")
def pegar_tarefa(
    tarefa_id: int,
    dados: VersaoLida,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
    funcoes: RepoFuncoesDep,
) -> Pedido:
    """Pegar para mim: só quem pegou decide; as outras pessoas da função veem quem pegou."""
    achado = repo.tarefa(tarefa_id)
    if achado is None or usuario.login not in achado[0].responsaveis:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarefa não encontrada")
    _t, inst = achado
    p = _versao_do_pedido(repo, inst)
    nomes = _nomes(usuarios)
    antes = len(inst.eventos)
    try:
        criar_motor(repo, catalogo, usuarios, funcoes).pegar(
            inst, tarefa_id, usuario.login, dados.versao
        )
    except TarefaJaConcluida as erro:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta tarefa já foi concluída por outra pessoa."
        ) from erro
    except TarefaPegada as erro:
        raise _ja_pegou(erro, nomes) from erro
    except DecisaoInvalida as erro:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(erro)) from erro
    avisar_historico(inst, p.nome, antes, usuario.login, _nomes(usuarios))
    return _pedido(inst, p, usuario, nomes, catalogo)


@router.post("/tarefas/{tarefa_id}/devolver")
def devolver_tarefa(
    tarefa_id: int,
    dados: VersaoLida,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
    funcoes: RepoFuncoesDep,
    avisos: AvisosDep,
) -> Pedido:
    """Abandonar: volta para todos da função. Um admin também libera a de outra pessoa."""
    achado = repo.tarefa(tarefa_id)
    if achado is None or (usuario.login not in achado[0].responsaveis and not usuario.eh_dev):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarefa não encontrada")
    t, inst = achado
    p = _versao_do_pedido(repo, inst)
    nomes = _nomes(usuarios)
    try:
        quem = criar_motor(repo, catalogo, usuarios, funcoes).devolver(
            inst, tarefa_id, usuario.login, dados.versao, forcar=usuario.eh_dev
        )
    except TarefaJaConcluida as erro:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Esta tarefa já foi concluída por outra pessoa."
        ) from erro
    except TarefaPegada as erro:
        raise _ja_pegou(erro, nomes) from erro
    except DecisaoInvalida as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    for login in t.responsaveis:
        if login != usuario.login:
            avisos.registrar(
                login,
                "tarefa",
                f"Tarefa disponível: {t.titulo}",
                f"{p.nome} · #{inst.protocolo} · {nomes.get(quem, quem)} não está mais com ela",
                inst.protocolo,
            )
    return _pedido(inst, p, usuario, nomes, catalogo)


@router.get("/pedidos/meus")
def meus_pedidos(
    usuario: UsuarioDep, repo: RepoDep, usuarios: RepoUsuariosDep
) -> list[PedidoResumo]:
    nomes = _nomes(usuarios)
    saida = []
    for inst in repo.instancias_de(usuario.login):
        p = _versao_do_pedido(repo, inst)
        etapas = _etapas(p, inst, nomes)
        saida.append(
            PedidoResumo(
                protocolo=inst.protocolo,
                processo=p.codigo,
                nome_processo=p.nome,
                status=inst.status,
                situacao=_situacao(inst, nomes, usuario.eh_dev),
                criada_em=inst.criada_em,
                etapas_total=len(etapas),
                etapas_feitas=sum(1 for e in etapas if e.estado == "feito"),
            )
        )
    return saida


@router.get("/pedidos/{protocolo}")
def obter_pedido(
    protocolo: str,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
) -> Pedido:
    inst = _instancia_visivel(repo, protocolo, usuario)
    p = _versao_do_pedido(repo, inst)
    return _pedido(inst, p, usuario, _nomes(usuarios), catalogo)


@router.post("/pedidos/{protocolo}/comentarios", status_code=status.HTTP_201_CREATED)
def comentar(
    protocolo: str,
    dados: NovoComentario,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
) -> Pedido:
    inst = _instancia_visivel(repo, protocolo, usuario)
    antes = len(inst.eventos)
    inst.eventos.append(
        Evento(agora_local(), "comentario", "Comentário", dados.texto.strip(), usuario.login)
    )
    p = _versao_do_pedido(repo, inst)
    avisar_historico(inst, p.nome, antes, usuario.login, _nomes(usuarios))
    return _pedido(inst, p, usuario, _nomes(usuarios), catalogo)


@router.post("/pedidos/{protocolo}/cancelar")
def cancelar_pedido(
    protocolo: str,
    dados: Cancelamento,
    usuario: UsuarioDep,
    repo: RepoDep,
    catalogo: CatalogoDep,
    usuarios: RepoUsuariosDep,
    funcoes: RepoFuncoesDep,
    avisos: AvisosDep,
) -> Pedido:
    inst = _instancia_visivel(repo, protocolo, usuario)
    if usuario.login != inst.solicitante and not usuario.eh_dev:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Só quem pediu pode cancelar o pedido.")
    p = _versao_do_pedido(repo, inst)
    com_tarefa = {r for t in inst.tarefas if t.status == "aberta" for r in t.responsaveis}
    try:
        criar_motor(repo, catalogo, usuarios, funcoes).cancelar(
            p, inst, usuario.login, dados.motivo
        )
    except DecisaoInvalida as erro:
        raise HTTPException(status.HTTP_409_CONFLICT, str(erro)) from erro
    nomes = _nomes(usuarios)
    quem = nomes.get(usuario.login, usuario.login)
    for login in com_tarefa | {inst.solicitante}:
        if login != usuario.login:
            avisos.registrar(
                login,
                "cancelado",
                f"Pedido #{protocolo} cancelado",
                f"{p.nome} · por {quem}",
                protocolo,
            )
    return _pedido(inst, p, usuario, nomes, catalogo)


# ---------- avisos dentro do sistema ----------


@router.get("/avisos")
def meus_avisos(usuario: UsuarioDep, avisos: AvisosDep) -> Avisos:
    return Avisos(
        nao_lidos=avisos.nao_lidos(usuario.login),
        avisos=[
            AvisoSaida(
                id=a.id,
                tipo=a.tipo,
                titulo=a.titulo,
                texto=a.texto,
                protocolo=a.protocolo,
                em=a.em,
                lido=a.lido,
            )
            for a in avisos.de(usuario.login)
        ],
    )


@router.delete("/avisos", status_code=status.HTTP_204_NO_CONTENT)
def limpar_avisos(usuario: UsuarioDep, avisos: AvisosDep) -> None:
    avisos.limpar(usuario.login)


@router.post("/avisos/lidos", status_code=status.HTTP_204_NO_CONTENT)
def marcar_avisos_lidos(usuario: UsuarioDep, avisos: AvisosDep) -> None:
    avisos.marcar_lidos(usuario.login)


# ---------- anexos: o arquivo vai antes, o pedido guarda só id, nome e tamanho ----------

# abertos no navegador; o resto (ex.: SVG, que pode ter script) só é baixado
_ABRE_NO_NAVEGADOR = {"image/png", "image/jpeg", "image/gif", "image/webp", "application/pdf"}


class AnexoEnviado(BaseModel):
    id: str
    nome: str
    tamanho: int
    tipo: str


@router.post("/anexos", status_code=status.HTTP_201_CREATED)
async def enviar_anexo(
    request: Request, nome: str, usuario: UsuarioDep, anexos: AnexosDep
) -> AnexoEnviado:
    """Corpo da requisição = o arquivo; o tipo vem no Content-Type."""
    tipo = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if not (tipo.startswith("image/") or tipo == "application/pdf"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Envie imagens ou PDF.")
    conteudo = await request.body()
    if not conteudo:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "O arquivo está vazio.")
    if len(conteudo) > LIMITE_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Arquivo maior que 10 MB.")
    nome = nome.strip()[:200] or "arquivo"
    a = anexos.guardar(nome, tipo, conteudo, usuario.login)
    return AnexoEnviado(id=a.id, nome=a.nome, tamanho=len(conteudo), tipo=a.tipo)


@router.get("/anexos/{anexo_id}")
def abrir_anexo(anexo_id: str, usuario: UsuarioDep, anexos: AnexosDep, repo: RepoDep) -> Response:
    """Quem enviou, ou quem pode ver um pedido que cita o anexo."""
    a = anexos.obter(anexo_id)
    pode = a is not None and (
        a.enviado_por == usuario.login
        or any(
            _pode_ver(inst, usuario) and _cita_anexo(inst.dados, anexo_id)
            for inst in repo.todas_instancias()
        )
    )
    if a is None or not pode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Anexo não encontrado")
    modo = "inline" if a.tipo in _ABRE_NO_NAVEGADOR else "attachment"
    nome_seguro = quote(a.nome)
    return Response(
        a.conteudo,
        media_type=a.tipo if a.tipo in _ABRE_NO_NAVEGADOR else "application/octet-stream",
        headers={
            "Content-Disposition": f"{modo}; filename*=UTF-8''{nome_seguro}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=3600",
        },
    )
