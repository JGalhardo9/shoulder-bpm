"""Funções: papéis que as pessoas exercem nos processos ("Gerência Comercial", "RH").

Uma função é criada na tela Usuários (ou direto no construtor) e tem membros. No desenho do
processo, cada raia é uma função; as atividades da raia vão para os membros dela.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.infra.modelos import FuncaoBanco, FuncaoMembro


def agora() -> datetime:
    return datetime.now(UTC)


@dataclass
class Funcao:
    id: str
    nome: str
    membros: tuple[str, ...] = ()  # logins
    # quem tem a função também tem subfunção (as lojas em que atua), ex.: gerência de loja
    tem_subfuncao: bool = False
    criada_por: str | None = None
    criada_em: datetime = field(default_factory=agora)


class RegraFuncaoViolada(Exception):
    """Operação recusada (mensagem pronta para a tela)."""


class FuncaoNaoEncontrada(Exception):
    pass


def _slug(nome: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "_", sem_acento).strip("_")[:50]
    return s if s and s[0].isalpha() else f"f_{s}"


def _nome_limpo(nome: str) -> str:
    nome = " ".join(nome.split())
    if not 2 <= len(nome) <= 60:
        raise RegraFuncaoViolada("O nome da função precisa ter de 2 a 60 letras.")
    return nome


def _id_livre(nome: str, usados: Iterable[str]) -> str:
    usados = set(usados)
    base = _slug(nome)
    fid = base
    for n in range(2, 1000):
        if fid not in usados:
            break
        fid = f"{base}_{n}"
    return fid


def _conferir_nome_livre(
    nome: str, existentes: Iterable[tuple[str, str]], exceto: str | None
) -> None:
    """`existentes`: pares (id, nome) das funções que já existem."""
    if any(n.lower() == nome.lower() and fid != exceto for fid, n in existentes):
        raise RegraFuncaoViolada(f"Já existe a função “{nome}”.")


class RepositorioFuncoes(Protocol):
    def incluir_exemplo(self, f: Funcao) -> None: ...
    def listar(self) -> list[Funcao]: ...
    def obter(self, funcao_id: str) -> Funcao | None: ...
    def membros(self, funcao_id: str) -> tuple[str, ...]: ...
    def criar(
        self, nome: str, membros: tuple[str, ...], por: str, tem_subfuncao: bool = False
    ) -> Funcao: ...
    def atualizar(
        self,
        funcao_id: str,
        nome: str,
        membros: tuple[str, ...],
        tem_subfuncao: bool | None = None,
    ) -> Funcao: ...
    def remover(self, funcao_id: str) -> None: ...
    def definir_da_pessoa(self, login: str, funcao_ids: tuple[str, ...]) -> None: ...
    def tirar_pessoa(self, login: str) -> None: ...


class RepositorioFuncoesMemoria:
    """Protótipo: funções na memória da API."""

    _PERSISTIR = ("_funcoes",)  # o que vai para o arquivo do protótipo

    def __init__(self, iniciais: list[Funcao] | None = None) -> None:
        self._funcoes: dict[str, Funcao] = {f.id: f for f in iniciais or []}

    def incluir_exemplo(self, f: Funcao) -> None:
        self._funcoes.setdefault(f.id, f)

    def listar(self) -> list[Funcao]:
        return sorted(self._funcoes.values(), key=lambda f: f.nome.lower())

    def obter(self, funcao_id: str) -> Funcao | None:
        return self._funcoes.get(funcao_id)

    def membros(self, funcao_id: str) -> tuple[str, ...]:
        f = self._funcoes.get(funcao_id)
        return f.membros if f else ()

    def _nome_livre(self, nome: str, exceto: str | None = None) -> None:
        _conferir_nome_livre(nome, ((f.id, f.nome) for f in self._funcoes.values()), exceto)

    def criar(
        self, nome: str, membros: tuple[str, ...], por: str, tem_subfuncao: bool = False
    ) -> Funcao:
        nome = _nome_limpo(nome)
        self._nome_livre(nome)
        fid = _id_livre(nome, self._funcoes)
        f = Funcao(
            id=fid,
            nome=nome,
            membros=tuple(sorted(set(membros))),
            tem_subfuncao=tem_subfuncao,
            criada_por=por,
        )
        self._funcoes[fid] = f
        return f

    def atualizar(
        self,
        funcao_id: str,
        nome: str,
        membros: tuple[str, ...],
        tem_subfuncao: bool | None = None,
    ) -> Funcao:
        f = self._funcoes.get(funcao_id)
        if f is None:
            raise FuncaoNaoEncontrada
        nome = _nome_limpo(nome)
        self._nome_livre(nome, exceto=funcao_id)
        f.nome = nome
        f.membros = tuple(sorted(set(membros)))
        if tem_subfuncao is not None:
            f.tem_subfuncao = tem_subfuncao
        return f

    def remover(self, funcao_id: str) -> None:
        if self._funcoes.pop(funcao_id, None) is None:
            raise FuncaoNaoEncontrada

    def definir_da_pessoa(self, login: str, funcao_ids: tuple[str, ...]) -> None:
        """Coloca a pessoa exatamente nestas funções (e tira das outras)."""
        if set(funcao_ids) - set(self._funcoes):
            raise FuncaoNaoEncontrada
        for f in self._funcoes.values():
            fica = f.id in funcao_ids
            if fica and login not in f.membros:
                f.membros = tuple(sorted({*f.membros, login}))
            elif not fica and login in f.membros:
                f.membros = tuple(m for m in f.membros if m != login)

    def tirar_pessoa(self, login: str) -> None:
        """Quem perde o acesso sai de todas as funções."""
        for f in self._funcoes.values():
            f.membros = tuple(m for m in f.membros if m != login)


def _utc(d: datetime) -> datetime:
    return d.replace(tzinfo=UTC) if d.tzinfo is None else d


class RepositorioFuncoesSql:
    """Funções no schema bpm_lite (tabelas Funcao e FuncaoMembro), com as regras da memória."""

    def __init__(self, sessoes: sessionmaker[Session]) -> None:
        self._sessoes = sessoes

    @staticmethod
    def _funcao(f: FuncaoBanco) -> Funcao:
        return Funcao(
            id=f.id,
            nome=f.nome,
            membros=tuple(sorted(m.login for m in f.membros)),
            tem_subfuncao=f.tem_subfuncao,
            criada_por=f.criada_por,
            criada_em=_utc(f.criada_em),
        )

    @staticmethod
    def _todas(s: Session) -> list[FuncaoBanco]:
        return list(s.scalars(select(FuncaoBanco).options(selectinload(FuncaoBanco.membros))))

    @staticmethod
    def _trocar_membros(f: FuncaoBanco, logins: Iterable[str]) -> None:
        """Mexe só em quem entra e em quem sai (apagar e incluir a mesma chave dá conflito)."""
        novos = set(logins)
        f.membros = [m for m in f.membros if m.login in novos]
        atuais = {m.login for m in f.membros}
        f.membros.extend(FuncaoMembro(login=login) for login in sorted(novos - atuais))

    def incluir_exemplo(self, f: Funcao) -> None:
        with self._sessoes.begin() as s:
            if s.get(FuncaoBanco, f.id) is None:
                linha = FuncaoBanco(
                    id=f.id, nome=f.nome, tem_subfuncao=f.tem_subfuncao, criada_por=f.criada_por
                )
                self._trocar_membros(linha, f.membros)
                s.add(linha)

    def listar(self) -> list[Funcao]:
        with self._sessoes() as s:
            funcoes = [self._funcao(f) for f in self._todas(s)]
        return sorted(funcoes, key=lambda f: f.nome.lower())

    def obter(self, funcao_id: str) -> Funcao | None:
        with self._sessoes() as s:
            f = s.get(FuncaoBanco, funcao_id)
            return self._funcao(f) if f else None

    def membros(self, funcao_id: str) -> tuple[str, ...]:
        with self._sessoes() as s:
            logins = s.scalars(
                select(FuncaoMembro.login).where(FuncaoMembro.funcao_id == funcao_id)
            )
            return tuple(sorted(logins))

    def criar(
        self, nome: str, membros: tuple[str, ...], por: str, tem_subfuncao: bool = False
    ) -> Funcao:
        nome = _nome_limpo(nome)
        with self._sessoes.begin() as s:
            todas = self._todas(s)
            _conferir_nome_livre(nome, ((f.id, f.nome) for f in todas), None)
            linha = FuncaoBanco(
                id=_id_livre(nome, (f.id for f in todas)),
                nome=nome,
                tem_subfuncao=tem_subfuncao,
                criada_por=por,
                criada_em=datetime.now(UTC).replace(tzinfo=None),
            )
            self._trocar_membros(linha, membros)
            s.add(linha)
            s.flush()
            return self._funcao(linha)

    def atualizar(
        self,
        funcao_id: str,
        nome: str,
        membros: tuple[str, ...],
        tem_subfuncao: bool | None = None,
    ) -> Funcao:
        with self._sessoes.begin() as s:
            todas = self._todas(s)
            linha = next((f for f in todas if f.id == funcao_id), None)
            if linha is None:
                raise FuncaoNaoEncontrada
            nome = _nome_limpo(nome)
            _conferir_nome_livre(nome, ((f.id, f.nome) for f in todas), funcao_id)
            linha.nome = nome
            self._trocar_membros(linha, membros)
            if tem_subfuncao is not None:
                linha.tem_subfuncao = tem_subfuncao
            s.flush()
            return self._funcao(linha)

    def remover(self, funcao_id: str) -> None:
        with self._sessoes.begin() as s:
            linha = s.get(FuncaoBanco, funcao_id)
            if linha is None:
                raise FuncaoNaoEncontrada
            s.delete(linha)

    def definir_da_pessoa(self, login: str, funcao_ids: tuple[str, ...]) -> None:
        with self._sessoes.begin() as s:
            todas = self._todas(s)
            if set(funcao_ids) - {f.id for f in todas}:
                raise FuncaoNaoEncontrada
            for f in todas:
                logins = {m.login for m in f.membros}
                if f.id in funcao_ids:
                    logins.add(login)
                else:
                    logins.discard(login)
                self._trocar_membros(f, logins)

    def tirar_pessoa(self, login: str) -> None:
        with self._sessoes.begin() as s:
            for f in self._todas(s):
                self._trocar_membros(f, (m.login for m in f.membros if m.login != login))
