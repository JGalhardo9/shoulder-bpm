"""Usuários: perfil vindo do login, registro no sistema e gestão de admins."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infra.modelos import Grupo, Usuario


def agora() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class PerfilExterno:
    """O que o provedor de identidade diz sobre a pessoa no login."""

    login: str
    nome: str
    email: str | None
    grupos: tuple[str, ...]


@dataclass
class RegistroUsuario:
    id: int
    login: str
    nome: str
    email: str | None
    admin: bool = False  # marcado na tela Usuários (além do grupo do AD)
    grupos: tuple[str, ...] = ()
    criado_em: datetime = field(default_factory=agora)
    cadastrado_por: str | None = None  # None = entrou sozinho pelo login
    ultimo_login_em: datetime | None = None

    def eh_admin(self, grupo_dev: str) -> bool:
        return self.admin or grupo_dev in self.grupos


@dataclass(frozen=True)
class EventoUsuario:
    em: datetime
    por: str
    alvo: str
    acao: str  # "cadastrou", "deu admin", "tirou admin"


class RegraUsuarioViolada(Exception):
    """Operação recusada por uma regra de negócio (mensagem pronta para a tela)."""


class UsuarioNaoEncontrado(Exception):
    pass


class RepositorioUsuarios(Protocol):
    def sincronizar(self, perfil: PerfilExterno) -> RegistroUsuario:
        """Grava ou atualiza o usuário no login e devolve o registro."""
        ...

    def listar(self) -> list[RegistroUsuario]: ...

    def cadastrar(self, email: str, admin: bool, por: str) -> RegistroUsuario: ...

    def definir_admin(
        self, usuario_id: int, admin: bool, por: str, grupo_dev: str
    ) -> RegistroUsuario: ...

    def historico(self) -> list[EventoUsuario]: ...


class RepositorioUsuariosMemoria:
    """Protótipo: usuários na memória da API (somem quando ela reinicia)."""

    def __init__(self, iniciais: list[RegistroUsuario] | None = None) -> None:
        self._usuarios: dict[int, RegistroUsuario] = {}
        self._eventos: list[EventoUsuario] = []
        for r in iniciais or []:
            self._usuarios[r.id] = r

    def _proximo_id(self) -> int:
        return max(self._usuarios, default=0) + 1

    def _buscar(self, login: str, email: str | None) -> RegistroUsuario | None:
        chaves = {login.lower()} | ({email.lower()} if email else set())
        for r in self._usuarios.values():
            if r.login.lower() in chaves or (r.email and r.email.lower() in chaves):
                return r
        return None

    def sincronizar(self, perfil: PerfilExterno) -> RegistroUsuario:
        r = self._buscar(perfil.login, perfil.email)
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
        return sorted(self._usuarios.values(), key=lambda r: r.nome.lower())

    def cadastrar(self, email: str, admin: bool, por: str) -> RegistroUsuario:
        email = email.strip().lower()
        if self._buscar(email, email):
            raise RegraUsuarioViolada(f"{email} já está cadastrado.")
        r = RegistroUsuario(
            id=self._proximo_id(),
            login=email,
            nome=email,
            email=email,
            admin=admin,
            cadastrado_por=por,
        )
        self._usuarios[r.id] = r
        self._registrar(por, email, "cadastrou como admin" if admin else "cadastrou")
        return r

    def definir_admin(
        self, usuario_id: int, admin: bool, por: str, grupo_dev: str
    ) -> RegistroUsuario:
        r = self._usuarios.get(usuario_id)
        if r is None:
            raise UsuarioNaoEncontrado
        if r.admin == admin:
            return r
        if not admin:
            if r.login == por:
                raise RegraUsuarioViolada("Você não pode tirar o seu próprio acesso de admin.")
            if grupo_dev in r.grupos:
                raise RegraUsuarioViolada(
                    f"{r.nome} é admin pelo grupo {grupo_dev} do AD; tire pelo AD."
                )
            outros = [u for u in self._usuarios.values() if u.id != r.id and u.eh_admin(grupo_dev)]
            if not outros:
                raise RegraUsuarioViolada("O sistema precisa de pelo menos um admin.")
        r.admin = admin
        self._registrar(por, r.login, "deu admin" if admin else "tirou admin")
        return r

    def historico(self) -> list[EventoUsuario]:
        return list(reversed(self._eventos))

    def _registrar(self, por: str, alvo: str, acao: str) -> None:
        self._eventos.append(EventoUsuario(em=agora(), por=por, alvo=alvo, acao=acao))


class RepositorioUsuariosSql:
    """MVP (com banco). No protótipo só o login é implementado."""

    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def sincronizar(self, perfil: PerfilExterno) -> RegistroUsuario:
        s = self._sessao
        usuario = s.scalar(select(Usuario).where(Usuario.login == perfil.login))
        if usuario is None:
            usuario = Usuario(login=perfil.login, nome=perfil.nome)
            s.add(usuario)
        usuario.nome = perfil.nome
        usuario.email = perfil.email
        usuario.ativo = True
        usuario.ultimo_login_em = agora().replace(tzinfo=None)

        nomes = sorted(set(perfil.grupos))
        existentes = (
            {g.nome: g for g in s.scalars(select(Grupo).where(Grupo.nome.in_(nomes)))}
            if nomes
            else {}
        )
        grupos = []
        for nome in nomes:
            grupo = existentes.get(nome)
            if grupo is None:
                grupo = Grupo(nome=nome)
                s.add(grupo)
            grupos.append(grupo)
        usuario.grupos = grupos

        s.commit()
        return RegistroUsuario(
            id=usuario.id,
            login=usuario.login,
            nome=usuario.nome,
            email=usuario.email,
            grupos=perfil.grupos,
        )

    def listar(self) -> list[RegistroUsuario]:
        raise NotImplementedError("Gestão de usuários com banco entra no MVP")

    def cadastrar(self, email: str, admin: bool, por: str) -> RegistroUsuario:
        raise NotImplementedError("Gestão de usuários com banco entra no MVP")

    def definir_admin(
        self, usuario_id: int, admin: bool, por: str, grupo_dev: str
    ) -> RegistroUsuario:
        raise NotImplementedError("Gestão de usuários com banco entra no MVP")

    def historico(self) -> list[EventoUsuario]:
        raise NotImplementedError("Gestão de usuários com banco entra no MVP")
