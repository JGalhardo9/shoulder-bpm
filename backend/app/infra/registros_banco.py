"""Avisos, anexos, e-mails, log de acessos e lojas do BPM no schema bpm_lite.

Cada classe herda a versão em memória (mesma interface, mesmas regras) e grava no banco.
As datas vão em UTC sem fuso e voltam em UTC.
"""

import threading
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.infra.acessos import Acesso, LogAcessosMemoria
from app.infra.anexos import AnexosMemoria, Arquivo
from app.infra.avisos import Aviso, AvisosMemoria
from app.infra.email import CaixaEmails, Destinatario, Email
from app.infra.lojas import Loja, RepositorioLojasMemoria
from app.infra.modelos import AcessoBanco, AnexoBanco, AvisoBanco, EmailBanco, LojaBanco


def _para_banco(d: datetime) -> datetime:
    return d.astimezone(UTC).replace(tzinfo=None)


def _do_banco(d: datetime) -> datetime:
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d


class AvisosSql(AvisosMemoria):
    def __init__(self, sessoes: sessionmaker[Session]) -> None:
        super().__init__()
        self._sessoes = sessoes

    def registrar(self, login: str, tipo: str, titulo: str, texto: str, protocolo: str) -> None:
        with self._sessoes.begin() as s:
            s.add(
                AvisoBanco(
                    login=login,
                    tipo=tipo,
                    titulo=titulo,
                    texto=texto,
                    protocolo=protocolo,
                    em=_para_banco(datetime.now(UTC)),
                    lido=False,
                )
            )

    def de(self, login: str, limite: int = 30) -> list[Aviso]:
        with self._sessoes() as s:
            linhas = s.scalars(
                select(AvisoBanco)
                .where(AvisoBanco.login == login)
                .order_by(AvisoBanco.id.desc())
                .limit(limite)
            )
            return [
                Aviso(
                    a.id, a.login, a.tipo, a.titulo, a.texto, a.protocolo, _do_banco(a.em), a.lido
                )
                for a in linhas
            ]

    def nao_lidos(self, login: str) -> int:
        with self._sessoes() as s:
            return (
                s.scalar(
                    select(func.count())
                    .select_from(AvisoBanco)
                    .where(AvisoBanco.login == login, AvisoBanco.lido.is_(False))
                )
                or 0
            )

    def limpar(self, login: str) -> None:
        with self._sessoes.begin() as s:
            s.execute(delete(AvisoBanco).where(AvisoBanco.login == login))

    def marcar_lidos(self, login: str) -> None:
        with self._sessoes.begin() as s:
            s.execute(update(AvisoBanco).where(AvisoBanco.login == login).values(lido=True))


class AnexosSql(AnexosMemoria):
    """No protótipo o arquivo fica no próprio banco (VARBINARY(max)); no MVP pode ir para uma
    pasta do servidor, com só o caminho na tabela."""

    def __init__(self, sessoes: sessionmaker[Session]) -> None:
        super().__init__()
        self._sessoes = sessoes

    def guardar(self, nome: str, tipo: str, conteudo: bytes, por: str) -> Arquivo:
        a = super().guardar(nome, tipo, conteudo, por)
        self._arquivos.pop(a.id)  # só no banco
        with self._sessoes.begin() as s:
            s.add(
                AnexoBanco(
                    id=a.id,
                    nome=a.nome,
                    tipo=a.tipo,
                    conteudo=a.conteudo,
                    enviado_por=a.enviado_por,
                    em=_para_banco(a.em),
                )
            )
        return a

    def obter(self, anexo_id: str) -> Arquivo | None:
        with self._sessoes() as s:
            a = s.get(AnexoBanco, anexo_id)
            if a is None:
                return None
            return Arquivo(a.id, a.nome, a.tipo, a.conteudo, a.enviado_por, _do_banco(a.em))


def _email(e: EmailBanco) -> Email:
    return Email(
        id=e.id,
        para=[Destinatario(d["nome"], d.get("email")) for d in e.para],
        assunto=e.assunto,
        texto=e.texto,
        protocolo=e.protocolo,
        link=e.link,
        em=_do_banco(e.em),
        situacao=e.situacao,
        erro=e.erro,
        desviado_para=e.desviado_para,
    )


class CaixaEmailsSql(CaixaEmails):
    def __init__(self, sessoes: sessionmaker[Session]) -> None:
        super().__init__()
        self._sessoes = sessoes

    def novo(self, **dados: object) -> Email:
        rascunho = Email(id=0, **dados)  # type: ignore[arg-type]
        with self._sessoes.begin() as s:
            linha = EmailBanco(
                para=[{"nome": d.nome, "email": d.email} for d in rascunho.para],
                assunto=rascunho.assunto,
                texto=rascunho.texto,
                protocolo=rascunho.protocolo,
                link=rascunho.link,
                em=_para_banco(rascunho.em),
                situacao=rascunho.situacao,
                erro=rascunho.erro,
                desviado_para=rascunho.desviado_para,
            )
            s.add(linha)
            s.flush()
            rascunho.id = linha.id
        return rascunho

    def listar(self, limite: int = 500) -> list[Email]:
        with self._sessoes() as s:
            linhas = s.scalars(select(EmailBanco).order_by(EmailBanco.id.desc()).limit(limite))
            return [_email(e) for e in linhas]

    def obter(self, email_id: int) -> Email | None:
        with self._sessoes() as s:
            e = s.get(EmailBanco, email_id)
            return _email(e) if e else None

    def atualizar(self, email: Email) -> None:
        with self._sessoes.begin() as s:
            s.execute(
                update(EmailBanco)
                .where(EmailBanco.id == email.id)
                .values(situacao=email.situacao, erro=email.erro)
            )


class LogAcessosSql(LogAcessosMemoria):
    """Guarda todos; a tela mostra os mais recentes (o mesmo limite da memória)."""

    def __init__(self, sessoes: sessionmaker[Session], limite: int = 5000) -> None:
        super().__init__(limite)
        self._sessoes = sessoes

    def registrar(self, acesso: Acesso) -> None:
        with self._sessoes.begin() as s:
            s.add(
                AcessoBanco(
                    login=acesso.login,
                    nome=acesso.nome,
                    resultado=str(acesso.resultado),
                    origem=acesso.origem,
                    ip=acesso.ip,
                    em=_para_banco(acesso.em),
                )
            )

    def listar(self, de: datetime | None = None, ate: datetime | None = None) -> list[Acesso]:
        consulta = select(AcessoBanco)
        if de is not None:
            consulta = consulta.where(AcessoBanco.em >= _para_banco(de))
        if ate is not None:
            consulta = consulta.where(AcessoBanco.em < _para_banco(ate))
        with self._sessoes() as s:
            linhas = s.scalars(consulta.order_by(AcessoBanco.id.desc()).limit(self._limite))
            return [
                Acesso(a.login, a.nome, a.resultado, a.origem, a.ip, _do_banco(a.em))
                for a in linhas
            ]


class RepositorioLojasSql(RepositorioLojasMemoria):
    """As regras ficam na memória; antes de cada operação o estado é lido do banco e, depois
    de uma mudança, gravado de volta (tabela Loja: as criadas no BPM e as da procedure com
    nome, marca ou "apagada" trocados)."""

    def __init__(self, sessoes: sessionmaker[Session], ler_procedure: Any) -> None:
        super().__init__(ler_procedure)
        self._sessoes = sessoes
        self._trava = threading.RLock()

    def _ler_estado(self) -> None:
        with self._sessoes() as s:
            linhas = list(s.scalars(select(LojaBanco)))
        bpm = [x for x in linhas if x.origem == "bpm"]
        self._criadas = {
            x.codigo: Loja(
                x.codigo,
                x.nome or "",
                x.marca or "",
                origem="bpm",
                criada_por=x.criada_por,
                criada_em=_do_banco(x.criada_em) if x.criada_em else None,
            )
            for x in bpm
            if not x.apagada
        }
        sistema = [x for x in linhas if x.origem != "bpm"]
        self._apagadas = {x.codigo for x in sistema if x.apagada}
        self._editadas = {
            x.codigo: (x.nome, x.marca)
            for x in sistema
            if x.nome is not None and x.marca is not None
        }
        # o código de uma loja criada no BPM nunca volta, nem depois de apagada
        numeros = [int(x.codigo[3:]) for x in bpm if x.codigo[3:].isdigit()]
        self._seq = max([0, *numeros])

    def _gravar_estado(self) -> None:
        with self._sessoes.begin() as s:
            ja_criadas = set(s.scalars(select(LojaBanco.codigo).where(LojaBanco.origem == "bpm")))
            s.execute(delete(LojaBanco))
            for codigo in sorted(ja_criadas - set(self._criadas)):  # apagada: o código fica
                s.add(LojaBanco(codigo=codigo, origem="bpm", apagada=True))
            for x in self._criadas.values():
                s.add(
                    LojaBanco(
                        codigo=x.id,
                        origem="bpm",
                        nome=x.nome,
                        marca=x.marca,
                        criada_por=x.criada_por,
                        criada_em=_para_banco(x.criada_em) if x.criada_em else None,
                    )
                )
            for codigo in sorted(set(self._editadas) | self._apagadas):
                nome, marca = self._editadas.get(codigo, (None, None))
                s.add(
                    LojaBanco(
                        codigo=codigo,
                        origem="sistema",
                        nome=nome,
                        marca=marca,
                        apagada=codigo in self._apagadas,
                    )
                )

    def listar(self) -> list[Loja]:
        with self._trava:
            self._ler_estado()
            return super().listar()

    def marcas(self) -> list[str]:
        with self._trava:
            self._ler_estado()
            return super().marcas()

    def criar(self, nome: str, marca: str, por: str) -> Loja:
        with self._trava:
            self._ler_estado()
            loja = super().criar(nome, marca, por)
            self._gravar_estado()
            return loja

    def editar(self, codigo: str, nome: str, marca: str) -> Loja:
        with self._trava:
            self._ler_estado()
            loja = super().editar(codigo, nome, marca)
            self._gravar_estado()
            return loja

    def remover(self, codigo: str) -> Loja:
        with self._trava:
            self._ler_estado()
            loja = super().remover(codigo)
            self._gravar_estado()
            return loja
