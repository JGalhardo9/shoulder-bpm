"""Usuários: dados do login, registro no sistema, acesso (usuário comum ou admin) e subfunção.

A subfunção são as lojas a que a pessoa tem acesso: marcas inteiras e lojas avulsas.
"""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.infra.modelos import Grupo, Usuario, UsuarioEvento


def agora() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class PerfilExterno:
    """O que o provedor de identidade diz sobre a pessoa no login."""

    login: str
    nome: str
    email: str | None
    grupos: tuple[str, ...]


class Perfil(StrEnum):
    USUARIO = "usuario"
    ADMIN = "admin"


@dataclass
class RegistroUsuario:
    id: int
    login: str
    nome: str
    email: str | None
    perfil: str = Perfil.USUARIO  # definido na tela Usuários (admin também vem do AD)
    marcas: tuple[str, ...] = ()  # subfunção: marcas inteiras (todas as lojas delas)
    lojas: tuple[str, ...] = ()  # subfunção: lojas avulsas, além das marcas
    grupos: tuple[str, ...] = ()
    criado_em: datetime = field(default_factory=agora)
    cadastrado_por: str | None = None  # None = entrou sozinho pelo login
    ultimo_login_em: datetime | None = None
    ativo: bool = True  # False = acesso removido na tela Usuários

    def eh_admin(self, grupo_dev: str) -> bool:
        return self.ativo and (self.perfil == Perfil.ADMIN or grupo_dev in self.grupos)

    def perfil_efetivo(self, grupo_dev: str) -> str:
        return Perfil.ADMIN if self.eh_admin(grupo_dev) else self.perfil


@dataclass(frozen=True)
class EventoUsuario:
    em: datetime
    por: str
    alvo: str
    acao: str  # "cadastrou", "mudou_perfil", "mudou_subfuncao", "removeu" ou "apagou"
    perfil: str
    marcas: tuple[str, ...] = ()
    lojas: tuple[str, ...] = ()


class RegraUsuarioViolada(Exception):
    """Operação recusada por uma regra de negócio (mensagem pronta para a tela)."""


class UsuarioNaoEncontrado(Exception):
    pass


class AcessoRemovido(Exception):
    """A pessoa teve o acesso removido por um admin e não entra mais."""


class RepositorioUsuarios(Protocol):
    def incluir_exemplo(self, r: RegistroUsuario) -> None:
        """Pessoa de exemplo do protótipo (ver `completar_exemplos`)."""
        ...

    def sincronizar(self, perfil: PerfilExterno) -> RegistroUsuario:
        """Grava ou atualiza o usuário no login e devolve o registro."""
        ...

    def listar(self) -> list[RegistroUsuario]: ...

    def cadastrar(
        self, email: str, perfil: str, marcas: tuple[str, ...], lojas: tuple[str, ...], por: str
    ) -> RegistroUsuario: ...

    def definir_perfil(
        self, usuario_id: int, perfil: str, por: str, grupo_dev: str
    ) -> RegistroUsuario: ...

    def definir_subfuncao(
        self, usuario_id: int, marcas: tuple[str, ...], lojas: tuple[str, ...], por: str
    ) -> RegistroUsuario:
        """Troca as lojas (marcas inteiras e avulsas) a que a pessoa tem acesso."""
        ...

    def remover(self, usuario_id: int, por: str, grupo_dev: str) -> RegistroUsuario:
        """Tira o acesso (o registro fica, para o histórico dos pedidos)."""
        ...

    def apagar(self, usuario_id: int, por: str, grupo_dev: str) -> RegistroUsuario:
        """Apaga de vez (só para quem não tem pedidos; quem chama confere)."""
        ...

    def historico(self) -> list[EventoUsuario]: ...


def _conferir_perfil(perfil: str) -> None:
    if perfil not in set(Perfil):
        raise RegraUsuarioViolada("Acesso inválido: escolha Usuário comum ou Admin.")


def _ordenar(itens: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(sorted(set(itens)))


def _conferir_deixa_de_ser_admin(
    r: RegistroUsuario, perfil: str, todos: list[RegistroUsuario], por: str, grupo_dev: str
) -> None:
    """Trocar o acesso: ninguém tira o próprio admin, nem o do AD, nem o do último admin."""
    if not (r.eh_admin(grupo_dev) and perfil != Perfil.ADMIN):
        return
    if r.login == por:
        raise RegraUsuarioViolada("Você não pode tirar o seu próprio acesso de admin.")
    if grupo_dev in r.grupos:
        raise RegraUsuarioViolada(f"{r.nome} é admin pelo grupo {grupo_dev} do AD; tire pelo AD.")
    if not any(u.id != r.id and u.eh_admin(grupo_dev) for u in todos):
        raise RegraUsuarioViolada("O sistema precisa de pelo menos um admin.")


def _conferir_pode_tirar(
    r: RegistroUsuario, todos: list[RegistroUsuario], por: str, grupo_dev: str, proprio: str
) -> None:
    """Remover ou apagar: não a si mesmo, nem admin do AD, nem o último admin."""
    if r.login == por:
        raise RegraUsuarioViolada(f"Você não pode {proprio}.")
    if grupo_dev in r.grupos:
        raise RegraUsuarioViolada(f"{r.nome} é admin pelo grupo {grupo_dev} do AD; tire pelo AD.")
    if r.eh_admin(grupo_dev) and not any(u.id != r.id and u.eh_admin(grupo_dev) for u in todos):
        raise RegraUsuarioViolada("O sistema precisa de pelo menos um admin.")


_REMOVER = "remover o seu próprio acesso"
_APAGAR = "apagar a sua própria conta"


class RepositorioUsuariosMemoria:
    """Protótipo: usuários na memória da API (somem quando ela reinicia)."""

    _PERSISTIR = ("_usuarios", "_eventos")  # o que vai para o arquivo do protótipo

    def __init__(self, iniciais: list[RegistroUsuario] | None = None) -> None:
        self._usuarios: dict[int, RegistroUsuario] = {}
        self._eventos: list[EventoUsuario] = []
        for r in iniciais or []:
            self._usuarios[r.id] = r

    def _proximo_id(self) -> int:
        return max(self._usuarios, default=0) + 1

    def incluir_exemplo(self, r: RegistroUsuario) -> None:
        """Pessoa de exemplo nova (ver `completar_exemplos`), com o próximo id livre.
        Quem já existe, mesmo com o acesso removido, não entra de novo."""
        if self._buscar(r.login, r.email) is None:
            self._usuarios[self._proximo_id()] = replace(r, id=self._proximo_id())

    def _buscar(self, login: str, email: str | None) -> RegistroUsuario | None:
        chaves = {login.lower()} | ({email.lower()} if email else set())
        for r in self._usuarios.values():
            if r.login.lower() in chaves or (r.email and r.email.lower() in chaves):
                return r
        return None

    def sincronizar(self, perfil: PerfilExterno) -> RegistroUsuario:
        r = self._buscar(perfil.login, perfil.email)
        if r is not None and not r.ativo:
            raise AcessoRemovido
        if r is None:
            r = RegistroUsuario(
                id=self._proximo_id(), login=perfil.login, nome=perfil.nome, email=perfil.email
            )
            self._usuarios[r.id] = r
        elif r.cadastrado_por and r.nome == r.login:
            r.nome = perfil.nome  # cadastrado só pelo e-mail: ganha o nome no 1º login
        r.grupos = perfil.grupos
        r.email = r.email or perfil.email
        r.ultimo_login_em = agora()
        return r

    def listar(self) -> list[RegistroUsuario]:
        """Só quem tem acesso (os removidos ficam guardados, fora da lista)."""
        ativos = (r for r in self._usuarios.values() if r.ativo)
        return sorted(ativos, key=lambda r: r.nome.lower())

    def cadastrar(
        self, email: str, perfil: str, marcas: tuple[str, ...], lojas: tuple[str, ...], por: str
    ) -> RegistroUsuario:
        email = email.strip().lower()
        existente = self._buscar(email, email)
        if existente and existente.ativo:
            raise RegraUsuarioViolada(f"{email} já está cadastrado.")
        _conferir_perfil(perfil)
        marcas, lojas = _ordenar(marcas), _ordenar(lojas)
        if existente:  # tinha sido removido: volta com a função escolhida agora
            existente.ativo = True
            existente.perfil, existente.marcas, existente.lojas = perfil, marcas, lojas
            existente.cadastrado_por = por
            self._registrar(por, existente.login, "cadastrou", perfil, marcas, lojas)
            return existente
        r = RegistroUsuario(
            id=self._proximo_id(),
            login=email,
            nome=email,
            email=email,
            perfil=perfil,
            marcas=marcas,
            lojas=lojas,
            cadastrado_por=por,
        )
        self._usuarios[r.id] = r
        self._registrar(por, email, "cadastrou", perfil, marcas, lojas)
        return r

    def _ativo(self, usuario_id: int) -> RegistroUsuario:
        r = self._usuarios.get(usuario_id)
        if r is None or not r.ativo:
            raise UsuarioNaoEncontrado
        return r

    def definir_subfuncao(
        self, usuario_id: int, marcas: tuple[str, ...], lojas: tuple[str, ...], por: str
    ) -> RegistroUsuario:
        r = self._ativo(usuario_id)
        marcas, lojas = _ordenar(marcas), _ordenar(lojas)
        if (r.marcas, r.lojas) == (marcas, lojas):
            return r
        r.marcas, r.lojas = marcas, lojas
        self._registrar(por, r.login, "mudou_subfuncao", r.perfil, marcas, lojas)
        return r

    def definir_perfil(
        self, usuario_id: int, perfil: str, por: str, grupo_dev: str
    ) -> RegistroUsuario:
        r = self._ativo(usuario_id)
        _conferir_perfil(perfil)
        if r.perfil == perfil:
            return r
        _conferir_deixa_de_ser_admin(r, perfil, list(self._usuarios.values()), por, grupo_dev)
        r.perfil = perfil
        self._registrar(por, r.login, "mudou_perfil", perfil, (), ())
        return r

    def remover(self, usuario_id: int, por: str, grupo_dev: str) -> RegistroUsuario:
        r = self._pode_tirar(usuario_id, por, grupo_dev, _REMOVER)
        r.ativo = False
        self._registrar(por, r.login, "removeu", r.perfil, (), ())
        return r

    def apagar(self, usuario_id: int, por: str, grupo_dev: str) -> RegistroUsuario:
        r = self._pode_tirar(usuario_id, por, grupo_dev, _APAGAR)
        del self._usuarios[usuario_id]
        self._registrar(por, r.login, "apagou", r.perfil, (), ())
        return r

    def _pode_tirar(
        self, usuario_id: int, por: str, grupo_dev: str, proprio: str
    ) -> RegistroUsuario:
        r = self._ativo(usuario_id)
        _conferir_pode_tirar(r, list(self._usuarios.values()), por, grupo_dev, proprio)
        return r

    def historico(self) -> list[EventoUsuario]:
        return list(reversed(self._eventos))

    def _registrar(
        self,
        por: str,
        alvo: str,
        acao: str,
        perfil: str,
        marcas: tuple[str, ...],
        lojas: tuple[str, ...],
    ) -> None:
        self._eventos.append(
            EventoUsuario(agora(), por, alvo, acao, perfil, marcas=marcas, lojas=lojas)
        )


def _utc(d: datetime | None) -> datetime | None:
    """O banco guarda a hora UTC sem fuso (DATETIME2); aqui ela volta com o fuso."""
    return d.replace(tzinfo=UTC) if d is not None and d.tzinfo is None else d


def _sem_fuso(d: datetime) -> datetime:
    return d.astimezone(UTC).replace(tzinfo=None)


class RepositorioUsuariosSql:
    """Usuários no schema bpm_lite (SQL Server em produção, PostgreSQL no desenvolvimento).

    Mesmas regras do repositório em memória. Cada operação abre a sua sessão e grava tudo de uma
    vez (`begin`): se uma regra recusar, nada muda.
    """

    def __init__(self, sessoes: sessionmaker[Session]) -> None:
        self._sessoes = sessoes

    @staticmethod
    def _registro(u: Usuario, grupos: tuple[str, ...] | None = None) -> RegistroUsuario:
        return RegistroUsuario(
            id=u.id,
            login=u.login,
            nome=u.nome,
            email=u.email,
            perfil=u.perfil,
            marcas=tuple(u.marcas or ()),
            lojas=tuple(u.lojas or ()),
            grupos=grupos if grupos is not None else tuple(sorted(g.nome for g in u.grupos)),
            criado_em=_utc(u.criado_em) or agora(),
            cadastrado_por=u.cadastrado_por,
            ultimo_login_em=_utc(u.ultimo_login_em),
            ativo=u.ativo,
        )

    @staticmethod
    def _todos(s: Session) -> list[Usuario]:
        return list(s.scalars(select(Usuario).options(selectinload(Usuario.grupos))))

    @staticmethod
    def _buscar(s: Session, login: str, email: str | None) -> Usuario | None:
        chaves = {login.lower()} | ({email.lower()} if email else set())
        return s.scalars(
            select(Usuario)
            .where(
                or_(func.lower(Usuario.login).in_(chaves), func.lower(Usuario.email).in_(chaves))
            )
            .order_by(Usuario.id)
        ).first()

    @staticmethod
    def _ativo(s: Session, usuario_id: int) -> Usuario:
        u = s.get(Usuario, usuario_id)
        if u is None or not u.ativo:
            raise UsuarioNaoEncontrado
        return u

    @staticmethod
    def _grupos(s: Session, nomes: tuple[str, ...]) -> list[Grupo]:
        unicos = sorted(set(nomes))
        if not unicos:
            return []
        existentes = {g.nome: g for g in s.scalars(select(Grupo).where(Grupo.nome.in_(unicos)))}
        grupos = []
        for nome in unicos:
            grupo = existentes.get(nome)
            if grupo is None:
                grupo = Grupo(nome=nome)
                s.add(grupo)
            grupos.append(grupo)
        return grupos

    @staticmethod
    def _registrar(
        s: Session,
        por: str,
        alvo: str,
        acao: str,
        perfil: str,
        marcas: tuple[str, ...] = (),
        lojas: tuple[str, ...] = (),
    ) -> None:
        s.add(
            UsuarioEvento(
                em=_sem_fuso(agora()),
                por=por,
                alvo=alvo,
                acao=acao,
                perfil=perfil,
                marcas=list(marcas),
                lojas=list(lojas),
            )
        )

    def incluir_exemplo(self, r: RegistroUsuario) -> None:
        with self._sessoes.begin() as s:
            if self._buscar(s, r.login, r.email) is None:
                s.add(
                    Usuario(
                        login=r.login,
                        nome=r.nome,
                        email=r.email,
                        perfil=r.perfil,
                        marcas=list(r.marcas),
                        lojas=list(r.lojas),
                        ativo=r.ativo,
                    )
                )

    def sincronizar(self, perfil: PerfilExterno) -> RegistroUsuario:
        with self._sessoes.begin() as s:
            u = self._buscar(s, perfil.login, perfil.email)
            if u is not None and not u.ativo:
                raise AcessoRemovido
            if u is None:
                u = Usuario(
                    login=perfil.login, nome=perfil.nome, email=perfil.email, perfil=Perfil.USUARIO
                )
                s.add(u)
            elif u.cadastrado_por and u.nome == u.login:
                u.nome = perfil.nome  # cadastrado só pelo e-mail: ganha o nome no 1º login
            u.ativo = True
            u.grupos = self._grupos(s, perfil.grupos)
            u.email = u.email or perfil.email
            u.ultimo_login_em = _sem_fuso(agora())
            s.flush()
            return self._registro(u, perfil.grupos)

    def listar(self) -> list[RegistroUsuario]:
        with self._sessoes() as s:
            ativos = [self._registro(u) for u in self._todos(s) if u.ativo]
        return sorted(ativos, key=lambda r: r.nome.lower())

    def cadastrar(
        self, email: str, perfil: str, marcas: tuple[str, ...], lojas: tuple[str, ...], por: str
    ) -> RegistroUsuario:
        email = email.strip().lower()
        with self._sessoes.begin() as s:
            u = self._buscar(s, email, email)
            if u is not None and u.ativo:
                raise RegraUsuarioViolada(f"{email} já está cadastrado.")
            _conferir_perfil(perfil)
            marcas, lojas = _ordenar(marcas), _ordenar(lojas)
            if u is None:
                u = Usuario(login=email, nome=email, email=email)
                s.add(u)
            u.ativo = True  # se tinha sido removido, volta com o acesso escolhido agora
            u.perfil, u.marcas, u.lojas = perfil, list(marcas), list(lojas)
            u.cadastrado_por = por
            self._registrar(s, por, u.login, "cadastrou", perfil, marcas, lojas)
            s.flush()
            return self._registro(u)

    def definir_subfuncao(
        self, usuario_id: int, marcas: tuple[str, ...], lojas: tuple[str, ...], por: str
    ) -> RegistroUsuario:
        marcas, lojas = _ordenar(marcas), _ordenar(lojas)
        with self._sessoes.begin() as s:
            u = self._ativo(s, usuario_id)
            if (tuple(u.marcas or ()), tuple(u.lojas or ())) != (marcas, lojas):
                u.marcas, u.lojas = list(marcas), list(lojas)
                self._registrar(s, por, u.login, "mudou_subfuncao", u.perfil, marcas, lojas)
            return self._registro(u)

    def definir_perfil(
        self, usuario_id: int, perfil: str, por: str, grupo_dev: str
    ) -> RegistroUsuario:
        with self._sessoes.begin() as s:
            u = self._ativo(s, usuario_id)
            _conferir_perfil(perfil)
            if u.perfil != perfil:
                todos = [self._registro(x) for x in self._todos(s)]
                _conferir_deixa_de_ser_admin(self._registro(u), perfil, todos, por, grupo_dev)
                u.perfil = perfil
                self._registrar(s, por, u.login, "mudou_perfil", perfil)
            return self._registro(u)

    def _tirar(
        self, s: Session, usuario_id: int, por: str, grupo_dev: str, proprio: str
    ) -> Usuario:
        u = self._ativo(s, usuario_id)
        todos = [self._registro(x) for x in self._todos(s)]
        _conferir_pode_tirar(self._registro(u), todos, por, grupo_dev, proprio)
        return u

    def remover(self, usuario_id: int, por: str, grupo_dev: str) -> RegistroUsuario:
        with self._sessoes.begin() as s:
            u = self._tirar(s, usuario_id, por, grupo_dev, _REMOVER)
            u.ativo = False
            self._registrar(s, por, u.login, "removeu", u.perfil)
            return self._registro(u)

    def apagar(self, usuario_id: int, por: str, grupo_dev: str) -> RegistroUsuario:
        with self._sessoes.begin() as s:
            u = self._tirar(s, usuario_id, por, grupo_dev, _APAGAR)
            r = self._registro(u)
            u.grupos = []
            s.delete(u)
            self._registrar(s, por, u.login, "apagou", u.perfil)
            return r

    def historico(self) -> list[EventoUsuario]:
        with self._sessoes() as s:
            linhas = s.scalars(select(UsuarioEvento).order_by(UsuarioEvento.id.desc()))
            return [
                EventoUsuario(
                    em=_utc(e.em) or agora(),
                    por=e.por,
                    alvo=e.alvo,
                    acao=e.acao,
                    perfil=e.perfil,
                    marcas=tuple(e.marcas or ()),
                    lojas=tuple(e.lojas or ()),
                )
                for e in linhas
            ]
