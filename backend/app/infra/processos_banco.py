"""Processos e versões no schema bpm_lite (SQL Server em produção, PostgreSQL no desenvolvimento).

Mesmo comportamento do repositório em memória, de quem herda as regras. Ficam no banco:

- `Processo`: código, nome, área, se foi apagado e qual versão está em homologação;
- `ProcessoVersao`: cada versão publicada ou que passou pela homologação, com a definição
  inteira em JSON (imutável, por isso guardada num cache depois de lida);
- `ProcessoRascunho`: o rascunho do construtor;
- `EnvioProducao`: os pedidos para levar a homologação para produção, com os e-mails;
- `Instancia`, `Tarefa`, `Evento` e `ExecucaoAutomacao`: os pedidos.

**Pedidos no protótipo:** o motor altera o pedido no próprio objeto, em muitos pontos da API.
Por isso a API lê todos os pedidos ao subir e, depois de cada alteração, `gravar_pedidos` grava
no banco os que mudaram (cada um inteiro, na mesma transação). Vale para uma API só por vez; no
MVP cada decisão vira uma transação com rowversion, como diz o CLAUDE.md.

As datas vão para o banco em UTC sem fuso e voltam no fuso da máquina, como `agora_local()`.
"""

import copy
import json
import threading
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.construtor import numeracao
from app.construtor.definicao import Processo
from app.infra.modelos import EnvioProducao as EnvioBanco
from app.infra.modelos import (
    EventoBanco,
    ExecucaoAutomacao,
    InstanciaBanco,
    ProcessoBanco,
    ProcessoRascunho,
    ProcessoVersao,
    TarefaBanco,
)
from app.infra.processos_memoria import (
    EmailSimulado,
    EnvioProducao,
    Publicacao,
    RepositorioProcessosMemoria,
)
from app.motor.motor import Evento, Execucao, Instancia, Tarefa


def _para_banco(d: datetime) -> datetime:
    """UTC sem fuso. Uma hora sem fuso é tomada como hora local (como faz o Python)."""
    return d.astimezone(UTC).replace(tzinfo=None)


def _do_banco(d: datetime) -> datetime:
    return d.replace(tzinfo=UTC).astimezone() if d.tzinfo is None else d.astimezone()


def _opcional(d: datetime | None) -> datetime | None:
    return _para_banco(d) if d is not None else None


def _opcional_do_banco(d: datetime | None) -> datetime | None:
    return _do_banco(d) if d is not None else None


def _json_puro(valor: Any) -> Any:
    """Só o que o JSON guarda (um valor diferente, como uma data, vira texto)."""
    return json.loads(json.dumps(valor, default=str))


def gravar_pedido(s: Session, i: Instancia) -> None:
    """Grava o pedido inteiro (tarefas, histórico e chamadas são regravados)."""
    for tabela in (TarefaBanco, EventoBanco, ExecucaoAutomacao):
        s.execute(delete(tabela).where(tabela.protocolo == i.protocolo))
    s.merge(
        InstanciaBanco(
            protocolo=i.protocolo,
            processo=i.processo,
            versao_processo=i.versao_processo,
            solicitante=i.solicitante,
            dados=_json_puro(i.dados),
            criada_em=_para_banco(i.criada_em),
            status=i.status,
            etapa_atual=i.etapa_atual,
            concluida_em=_opcional(i.concluida_em),
            teste=i.teste,
            inicio=i.inicio,
            caminho=list(i.caminho),
            atualizada_em=_para_banco(datetime.now(UTC)),
        )
    )
    s.flush()  # o pedido antes das linhas que apontam para ele
    s.add_all(
        TarefaBanco(
            id=t.id,
            protocolo=i.protocolo,
            etapa_id=t.etapa_id,
            titulo=t.titulo,
            responsaveis=list(t.responsaveis),
            responsavel_descricao=t.responsavel_descricao,
            criada_em=_para_banco(t.criada_em),
            prazo=t.prazo,
            status=t.status,
            decisao=t.decisao,
            observacao=t.observacao,
            concluida_por=t.concluida_por,
            concluida_em=_opcional(t.concluida_em),
            versao=t.versao,
            pegada_por=t.pegada_por,
            pegada_em=_opcional(t.pegada_em),
        )
        for t in i.tarefas
    )
    s.add_all(
        EventoBanco(
            protocolo=i.protocolo,
            ordem=n,
            em=_para_banco(e.em),
            tipo=e.tipo,
            titulo=e.titulo,
            detalhe=e.detalhe,
            usuario=e.usuario,
            etapa_id=e.etapa_id,
        )
        for n, e in enumerate(i.eventos, start=1)
    )
    s.add_all(
        ExecucaoAutomacao(
            protocolo=i.protocolo,
            ordem=n,
            em=_para_banco(x.em),
            etapa_id=x.etapa_id,
            etapa_titulo=x.etapa_titulo,
            procedure=x.procedure,
            parametros=_json_puro(x.parametros),
            sucesso=x.sucesso,
            linhas=_json_puro(x.linhas),
            erro=x.erro,
            duracao_ms=x.duracao_ms,
        )
        for n, x in enumerate(i.execucoes, start=1)
    )


def ler_pedidos(s: Session) -> list[Instancia]:
    tarefas: dict[str, list[Tarefa]] = defaultdict(list)
    for t in s.scalars(select(TarefaBanco).order_by(TarefaBanco.id)):
        tarefas[t.protocolo].append(
            Tarefa(
                id=t.id,
                protocolo=t.protocolo,
                etapa_id=t.etapa_id,
                titulo=t.titulo,
                responsaveis=tuple(t.responsaveis),
                responsavel_descricao=t.responsavel_descricao,
                criada_em=_do_banco(t.criada_em),
                prazo=t.prazo,
                status=t.status,
                decisao=t.decisao,
                observacao=t.observacao,
                concluida_por=t.concluida_por,
                concluida_em=_opcional_do_banco(t.concluida_em),
                versao=t.versao,
                pegada_por=t.pegada_por,
                pegada_em=_opcional_do_banco(t.pegada_em),
            )
        )
    eventos: dict[str, list[Evento]] = defaultdict(list)
    for e in s.scalars(select(EventoBanco).order_by(EventoBanco.protocolo, EventoBanco.ordem)):
        eventos[e.protocolo].append(
            Evento(_do_banco(e.em), e.tipo, e.titulo, e.detalhe, e.usuario, e.etapa_id)
        )
    execucoes: dict[str, list[Execucao]] = defaultdict(list)
    for x in s.scalars(
        select(ExecucaoAutomacao).order_by(ExecucaoAutomacao.protocolo, ExecucaoAutomacao.ordem)
    ):
        execucoes[x.protocolo].append(
            Execucao(
                em=_do_banco(x.em),
                etapa_id=x.etapa_id,
                etapa_titulo=x.etapa_titulo,
                procedure=x.procedure,
                parametros=x.parametros,
                sucesso=x.sucesso,
                linhas=x.linhas,
                erro=x.erro,
                duracao_ms=x.duracao_ms,
            )
        )
    return [
        Instancia(
            protocolo=i.protocolo,
            processo=i.processo,
            versao_processo=i.versao_processo,
            solicitante=i.solicitante,
            dados=i.dados,
            criada_em=_do_banco(i.criada_em),
            status=i.status,
            etapa_atual=i.etapa_atual,
            concluida_em=_opcional_do_banco(i.concluida_em),
            eventos=eventos[i.protocolo],
            tarefas=tarefas[i.protocolo],
            execucoes=execucoes[i.protocolo],
            teste=i.teste,
            inicio=i.inicio,
            caminho=tuple(i.caminho),
        )
        for i in s.scalars(select(InstanciaBanco).order_by(InstanciaBanco.protocolo))
    ]


def _definicao(p: Processo) -> dict[str, Any]:
    return p.model_dump(mode="json", by_alias=True)


def email_json(e: EmailSimulado) -> dict[str, Any]:
    return {"para": e.para, "assunto": e.assunto, "texto": e.texto, "em": e.em.isoformat()}


def _email(d: dict[str, Any]) -> EmailSimulado:
    return EmailSimulado(d["para"], d["assunto"], d["texto"], datetime.fromisoformat(d["em"]))


def _envio(e: EnvioBanco) -> EnvioProducao:
    return EnvioProducao(
        versao=e.versao,
        rotulo=e.rotulo,
        pedido_por=e.pedido_por,
        pedido_em=_do_banco(e.pedido_em),
        mudancas=list(e.mudancas),
        status=e.status,
        decidido_por=e.decidido_por,
        decidido_em=_do_banco(e.decidido_em) if e.decidido_em else None,
        motivo=e.motivo,
        emails=[_email(x) for x in e.emails],
    )


class RepositorioProcessosSql(RepositorioProcessosMemoria):
    """Versões publicadas são imutáveis; o rascunho é a única coisa editável."""

    # nada vai para o arquivo do protótipo: os pedidos também estão no banco
    _PERSISTIR: tuple[str, ...] = ()

    def __init__(self, sessoes: sessionmaker[Session], exemplos: Iterable[Processo] = ()) -> None:
        super().__init__([])
        self._sessoes = sessoes
        self._cache: dict[tuple[str, int], Processo] = {}  # versões lidas (nunca mudam)
        for p in exemplos:
            self.incluir_exemplo(p)
        self._trava = threading.Lock()
        self._gravados: dict[str, Instancia] = {}  # como cada pedido está no banco
        self._ler_pedidos()

    # ----- pedidos -----

    def _ler_pedidos(self) -> None:
        with self._sessoes() as s:
            pedidos = ler_pedidos(s)
        self._instancias = {i.protocolo: i for i in pedidos}
        self._gravados = copy.deepcopy(self._instancias)
        numeros = [int(p) for p in self._instancias if p.isdigit()]
        self._proximo_protocolo = max([510001, *(n + 1 for n in numeros)])
        ids = [t.id for i in pedidos for t in i.tarefas]
        self._proxima_tarefa = max([1, *(n + 1 for n in ids)])

    def gravar_pedidos(self) -> int:
        """Grava os pedidos que mudaram desde a última vez (a API chama depois de cada
        alteração). Devolve quantos foram gravados."""
        with self._trava:
            mudaram = [i for p, i in self._instancias.items() if self._gravados.get(p) != i]
            if not mudaram:
                return 0
            with self._sessoes.begin() as s:
                for i in mudaram:
                    gravar_pedido(s, i)
            for i in mudaram:
                self._gravados[i.protocolo] = copy.deepcopy(i)
            return len(mudaram)

    # ----- leitura -----

    def _ler(self, v: ProcessoVersao) -> Processo:
        chave = (v.codigo, v.versao)
        p = self._cache.get(chave)
        if p is None:
            p = self._cache[chave] = Processo.model_validate(v.definicao)
        return p

    @staticmethod
    def _proc(s: Session, codigo: str) -> ProcessoBanco | None:
        return s.get(ProcessoBanco, codigo)

    @staticmethod
    def _publicadas(s: Session, codigo: str) -> list[ProcessoVersao]:
        return list(
            s.scalars(
                select(ProcessoVersao)
                .where(ProcessoVersao.codigo == codigo, ProcessoVersao.publicada)
                .order_by(ProcessoVersao.ordem_publicacao)
            )
        )

    @staticmethod
    def _versao(s: Session, codigo: str, versao: int) -> ProcessoVersao | None:
        return s.scalars(
            select(ProcessoVersao).where(
                ProcessoVersao.codigo == codigo, ProcessoVersao.versao == versao
            )
        ).first()

    def _no_ar_de(self, s: Session, codigo: str) -> Processo | None:
        publicadas = self._publicadas(s, codigo)
        return self._ler(publicadas[-1]) if publicadas else None

    def _homologacao_de(self, s: Session, pr: ProcessoBanco | None) -> Processo | None:
        if pr is None or pr.apagado_em is not None or pr.versao_homologacao is None:
            return None
        v = self._versao(s, pr.codigo, pr.versao_homologacao)
        return self._ler(v) if v else None

    # ----- processos -----

    def _visiveis(self, homologacao: bool) -> dict[str, Processo]:
        with self._sessoes() as s:
            ativos = s.scalars(select(ProcessoBanco).where(ProcessoBanco.apagado_em.is_(None)))
            visiveis: dict[str, Processo] = {}
            for pr in ativos:
                p = (self._homologacao_de(s, pr) if homologacao else None) or self._no_ar_de(
                    s, pr.codigo
                )
                if p is not None:
                    visiveis[pr.codigo] = p
            return visiveis

    def obter(self, codigo: str, homologacao: bool = False) -> Processo | None:
        with self._sessoes() as s:
            pr = self._proc(s, codigo)
            if pr is None or pr.apagado_em is not None:
                return None
            h = self._homologacao_de(s, pr) if homologacao else None
            return h or self._no_ar_de(s, codigo)

    def versoes(self, codigo: str) -> list[Processo]:
        with self._sessoes() as s:
            pr = self._proc(s, codigo)
            if pr is None or pr.apagado_em is not None:
                return []
            return [self._ler(v) for v in self._publicadas(s, codigo)]

    def obter_versao(self, codigo: str, versao: int) -> Processo | None:
        with self._sessoes() as s:
            v = self._versao(s, codigo, versao)
            return self._ler(v) if v else None

    @staticmethod
    def _proxima(s: Session, codigo: str) -> int:
        maior = s.scalar(
            select(func.max(ProcessoVersao.versao)).where(ProcessoVersao.codigo == codigo)
        )
        return (maior or 0) + 1

    def proxima_versao(self, codigo: str) -> int:
        with self._sessoes() as s:
            return self._proxima(s, codigo)

    def publicacoes(self, codigo: str) -> list[Publicacao]:
        with self._sessoes() as s:
            return [
                Publicacao(v.versao, v.publicada_por, _do_banco(v.publicada_em))
                for v in self._publicadas(s, codigo)
                if v.publicada_por is not None and v.publicada_em is not None
            ]

    # ----- rascunhos (construtor) -----

    def rascunho(self, codigo: str) -> Processo | None:
        with self._sessoes() as s:
            r = s.get(ProcessoRascunho, codigo)
            return Processo.model_validate(r.definicao) if r else None

    def codigos(self) -> set[str]:
        with self._sessoes() as s:
            return set(
                s.scalars(select(ProcessoBanco.codigo).where(ProcessoBanco.apagado_em.is_(None)))
            )

    def codigo_usado(self, codigo: str) -> bool:
        with self._sessoes() as s:
            return self._proc(s, codigo) is not None

    def codigo_apagado(self, codigo: str) -> bool:
        with self._sessoes() as s:
            pr = self._proc(s, codigo)
            return pr is not None and pr.apagado_em is not None

    @staticmethod
    def _garantir(s: Session, p: Processo) -> ProcessoBanco:
        """A linha do processo, criada na primeira vez; nome e área seguem a última definição."""
        pr = s.get(ProcessoBanco, p.codigo)
        if pr is None:
            pr = ProcessoBanco(codigo=p.codigo, nome=p.nome, area=p.area)
            s.add(pr)
        pr.nome, pr.area = p.nome, p.area
        s.flush()  # a linha do processo vai antes das versões (chave estrangeira)
        return pr

    def _apagar_tudo(self, s: Session, codigo: str) -> None:
        """Nunca teve pedido: some de vez e o código fica livre para um processo novo."""
        for tabela in (EnvioBanco, ProcessoRascunho, ProcessoVersao):
            s.execute(delete(tabela).where(tabela.codigo == codigo))
        s.execute(delete(ProcessoBanco).where(ProcessoBanco.codigo == codigo))
        self._cache = {k: v for k, v in self._cache.items() if k[0] != codigo}

    def _sobrou_algo(self, s: Session, pr: ProcessoBanco) -> bool:
        return (
            pr.apagado_em is not None
            or pr.versao_homologacao is not None
            or s.get(ProcessoRascunho, pr.codigo) is not None
            or bool(self._publicadas(s, pr.codigo))
        )

    def excluir(self, codigo: str, por: str, em: datetime) -> None:
        com_pedidos = bool(self.instancias_do_processo(codigo))
        with self._sessoes.begin() as s:
            pr = self._proc(s, codigo)
            if pr is None:
                return
            s.execute(delete(ProcessoRascunho).where(ProcessoRascunho.codigo == codigo))
            pr.versao_homologacao = None
            self._cancelar(s, codigo, por, em)
            if com_pedidos:  # os pedidos antigos continuam citando o código: fica reservado
                pr.apagado_por, pr.apagado_em = por, _para_banco(em)
            else:
                self._apagar_tudo(s, codigo)

    def incluir_exemplo(self, p: Processo) -> bool:
        """Processo de exemplo novo. Não volta se o código já foi usado (até por um apagado)."""
        with self._sessoes.begin() as s:
            if self._proc(s, p.codigo) is not None:
                return False
            self._garantir(s, p)
            s.add(
                ProcessoVersao(
                    codigo=p.codigo,
                    versao=p.versao,
                    definicao=_definicao(p),
                    publicada=True,
                    ordem_publicacao=1,
                )
            )
            return True

    def salvar_rascunho(self, p: Processo) -> Processo:
        with self._sessoes.begin() as s:
            p = p.model_copy(update={"versao": self._proxima(s, p.codigo)})
            self._garantir(s, p)
            r = s.get(ProcessoRascunho, p.codigo)
            if r is None:
                s.add(ProcessoRascunho(codigo=p.codigo, definicao=_definicao(p)))
            else:
                r.definicao = _definicao(p)
                r.salvo_em = _para_banco(datetime.now(UTC))
            return p

    def apagar_versao(self, codigo: str, versao: int) -> None:
        """Só para versão sem pedidos (quem chama confere). Se era a do ar, a anterior volta."""
        with self._sessoes.begin() as s:
            v = self._versao(s, codigo, versao)
            if v is not None and v.publicada:
                if v.homologada:  # pedidos de teste antigos ainda a citam
                    v.publicada, v.ordem_publicacao = False, None
                    v.publicada_por = v.publicada_em = None
                else:
                    s.delete(v)
                    self._cache.pop((codigo, versao), None)
            s.flush()
            r = s.get(ProcessoRascunho, codigo)
            if r is not None:  # o rascunho fica com o número seguinte
                r.definicao = {**r.definicao, "versao": self._proxima(s, codigo)}

    def descartar_rascunho(self, codigo: str) -> None:
        with self._sessoes.begin() as s:
            s.execute(delete(ProcessoRascunho).where(ProcessoRascunho.codigo == codigo))
            pr = self._proc(s, codigo)
            if pr is not None and not self._sobrou_algo(s, pr):  # processo novo nunca publicado
                self._apagar_tudo(s, codigo)

    def _rotulo(self, s: Session, codigo: str, versao: int) -> str:
        v = self._versao(s, codigo, versao)
        if v is not None and v.rotulo:
            return v.rotulo
        sequencia = [self._ler(x) for x in self._publicadas(s, codigo)]
        return numeracao.em_sequencia(sequencia).get(versao, str(versao))

    def rotulo(self, codigo: str, versao: int) -> str:
        with self._sessoes() as s:
            return self._rotulo(s, codigo, versao)

    def _rotulo_do_rascunho(self, s: Session, codigo: str, rascunho: Processo) -> str:
        anterior = self._no_ar_de(s, codigo)
        rotulo_anterior = self._rotulo(s, codigo, anterior.versao) if anterior else None
        return numeracao.proximo(anterior, rotulo_anterior, rascunho)

    def rotulo_do_rascunho(self, codigo: str, rascunho: Processo) -> str:
        with self._sessoes() as s:
            return self._rotulo_do_rascunho(s, codigo, rascunho)

    def _tirar_rascunho(self, s: Session, codigo: str) -> Processo:
        r = s.get(ProcessoRascunho, codigo)
        if r is None:
            raise KeyError(codigo)
        p = Processo.model_validate(r.definicao)
        s.delete(r)
        return p

    def publicar(self, codigo: str, por: str, em: datetime) -> Processo:
        """Direto para o ar (usado pela aprovação da produção e pelos dados de exemplo)."""
        with self._sessoes.begin() as s:
            return self._colocar_no_ar(s, self._tirar_rascunho(s, codigo), por, em)

    def _colocar_no_ar(self, s: Session, p: Processo, por: str, em: datetime) -> Processo:
        rotulo = self._rotulo_do_rascunho(s, p.codigo, p)
        ordem = s.scalar(
            select(func.max(ProcessoVersao.ordem_publicacao)).where(
                ProcessoVersao.codigo == p.codigo
            )
        )
        self._garantir(s, p)
        v = self._versao(s, p.codigo, p.versao)
        if v is None:
            v = ProcessoVersao(codigo=p.codigo, versao=p.versao, definicao=_definicao(p))
            s.add(v)
        v.publicada, v.ordem_publicacao, v.rotulo = True, (ordem or 0) + 1, rotulo
        v.publicada_por, v.publicada_em = por, _para_banco(em)
        return p

    # ----- homologação e envio para produção -----

    def homologacao(self, codigo: str) -> Processo | None:
        with self._sessoes() as s:
            return self._homologacao_de(s, self._proc(s, codigo))

    def homologado_em(self, codigo: str) -> Publicacao | None:
        with self._sessoes() as s:
            pr = self._proc(s, codigo)
            if pr is None or pr.versao_homologacao is None or pr.homologado_em is None:
                return None
            return Publicacao(
                pr.versao_homologacao, pr.homologado_por or "", _do_banco(pr.homologado_em)
            )

    def publicar_em_homologacao(self, codigo: str, por: str, em: datetime) -> Processo:
        """O rascunho vira a versão de homologação (troca a que estava lá, que fica guardada
        para os pedidos de teste dela) e um pedido de produção em aberto é cancelado."""
        with self._sessoes.begin() as s:
            p = self._tirar_rascunho(s, codigo)
            self._cancelar(s, codigo, por, em, "Uma versão nova foi publicada na homologação.")
            pr = self._garantir(s, p)
            v = self._versao(s, codigo, p.versao)
            if v is None:
                v = ProcessoVersao(codigo=codigo, versao=p.versao, definicao=_definicao(p))
                s.add(v)
            v.homologada = True
            pr.versao_homologacao = p.versao
            pr.homologado_por, pr.homologado_em = por, _para_banco(em)
            return p

    def envios(self, codigo: str) -> list[EnvioProducao]:
        """Do mais novo para o mais antigo."""
        with self._sessoes() as s:
            linhas = s.scalars(
                select(EnvioBanco).where(EnvioBanco.codigo == codigo).order_by(EnvioBanco.id.desc())
            )
            return [_envio(e) for e in linhas]

    def pedir_producao(
        self, codigo: str, por: str, em: datetime, mudancas: list[str]
    ) -> EnvioProducao:
        with self._sessoes.begin() as s:
            h = self._homologacao_de(s, self._proc(s, codigo))
            if h is None:
                raise KeyError(codigo)
            linha = EnvioBanco(
                codigo=codigo,
                versao=h.versao,
                rotulo=self._rotulo_do_rascunho(s, codigo, h),
                pedido_por=por,
                pedido_em=_para_banco(em),
                mudancas=list(mudancas),
                status="aguardando",
                motivo="",
                emails=[],
            )
            s.add(linha)
            s.flush()
            return _envio(linha)

    @staticmethod
    def _aberto(s: Session, codigo: str) -> EnvioBanco | None:
        return s.scalars(
            select(EnvioBanco)
            .where(EnvioBanco.codigo == codigo, EnvioBanco.status == "aguardando")
            .order_by(EnvioBanco.id.desc())
        ).first()

    def decidir_envio(
        self, codigo: str, aprovado: bool, por: str, em: datetime, motivo: str = ""
    ) -> tuple[EnvioProducao, Processo | None]:
        """Aprovado: a versão de homologação vai para o ar. Recusado: fica na homologação."""
        with self._sessoes.begin() as s:
            linha = self._aberto(s, codigo)
            if linha is None:
                raise KeyError(codigo)
            linha.status = "aprovado" if aprovado else "recusado"
            linha.decidido_por, linha.decidido_em, linha.motivo = por, _para_banco(em), motivo
            if not aprovado:
                return _envio(linha), None
            pr = self._proc(s, codigo)
            h = self._homologacao_de(s, pr)
            assert pr is not None and h is not None
            pr.versao_homologacao = None
            pr.homologado_por = pr.homologado_em = None
            no_ar = self._colocar_no_ar(s, h, linha.pedido_por, em)
            return _envio(linha), no_ar

    def _cancelar(self, s: Session, codigo: str, por: str, em: datetime, motivo: str = "") -> None:
        linha = self._aberto(s, codigo)
        if linha is not None:
            linha.status = "cancelado"
            linha.decidido_por, linha.decidido_em, linha.motivo = por, _para_banco(em), motivo

    def _cancelar_envio(self, codigo: str, por: str, em: datetime, motivo: str = "") -> None:
        with self._sessoes.begin() as s:
            self._cancelar(s, codigo, por, em, motivo)

    def anotar_email(self, codigo: str, email: EmailSimulado) -> None:
        with self._sessoes.begin() as s:
            linha = s.scalars(
                select(EnvioBanco).where(EnvioBanco.codigo == codigo).order_by(EnvioBanco.id.desc())
            ).first()
            if linha is not None:
                linha.emails = [*linha.emails, email_json(email)]  # lista nova: o ORM percebe
