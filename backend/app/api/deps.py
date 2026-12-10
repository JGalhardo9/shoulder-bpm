"""Dependências comuns das rotas: usuário logado e repositórios."""

from typing import Annotated, Any

from fastapi import Depends, HTTPException, Request, status
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.config import Ambiente, Settings, get_settings
from app.infra.acessos import Acesso, LogAcessosMemoria, Resultado
from app.infra.anexos import AnexosMemoria
from app.infra.avisos import AvisosMemoria
from app.infra.db import BancoNaoConfigurado
from app.infra.email import CaixaEmails, EnviadorEmail
from app.infra.exemplos import funcoes_exemplo, usuarios_exemplo
from app.infra.funcoes import RepositorioFuncoes, RepositorioFuncoesMemoria, RepositorioFuncoesSql
from app.infra.usuarios import (
    AcessoRemovido,
    PerfilExterno,
    RepositorioUsuarios,
    RepositorioUsuariosMemoria,
    RepositorioUsuariosSql,
)

CHAVE_SESSAO = "usuario"
SettingsDep = Annotated[Settings, Depends(get_settings)]


def ambiente_exibido(request: Request, settings: Settings) -> str:
    """O ambiente de verdade; em desenvolvimento, "prod" se um admin ligou o modo produção.

    O modo muda a faixa, o login e o Construtor (só importa), como será em produção; os dados e
    as procedures continuam de desenvolvimento. Fora de `dev` não há troca.
    """
    if settings.ambiente == Ambiente.DESENVOLVIMENTO and getattr(
        request.app.state, "modo_producao", False
    ):
        return Ambiente.PRODUCAO.value
    return settings.ambiente.value


def edicao_de_processo(request: Request, settings: SettingsDep) -> None:
    """Em produção (de verdade ou no modo produção) os processos não são criados nem editados:
    vêm de homologação pelo Importar e entram no ar ao publicar."""
    if ambiente_exibido(request, settings) == Ambiente.PRODUCAO.value:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Em produção os processos não são editados aqui: crie e teste em homologação, "
            "exporte e use “Importar processo”.",
        )


EdicaoLiberada = Depends(edicao_de_processo)


class UsuarioLogado(BaseModel):
    id: int
    login: str
    nome: str
    email: str | None
    grupos: list[str]
    eh_dev: bool  # admin (grupo do AD ou marcado na tela Usuários)
    perfil: str = "usuario"  # usuario ou admin
    marcas: list[str] = []  # subfunção: marcas inteiras a que a pessoa tem acesso
    lojas: list[str] = []  # subfunção: lojas avulsas, além das marcas


# Protótipo: sem banco, usuários e funções ficam na memória da API, com pessoas de exemplo.
# Com BPM_DATABASE_URL, `usar_banco` troca os dois pelo schema bpm_lite (ver create_app).
_repo_usuarios: RepositorioUsuarios = RepositorioUsuariosMemoria(usuarios_exemplo())
_repo_funcoes: RepositorioFuncoes = RepositorioFuncoesMemoria(funcoes_exemplo())
_log_acessos = LogAcessosMemoria()
_avisos = AvisosMemoria()
_anexos = AnexosMemoria()
_emails = CaixaEmails()
_enviador = EnviadorEmail(lambda: _emails, get_settings)


def get_emails() -> CaixaEmails:
    return _emails


def get_enviador() -> EnviadorEmail:
    return _enviador


def get_avisos() -> AvisosMemoria:
    return _avisos


def get_anexos() -> AnexosMemoria:
    return _anexos


def get_log_acessos() -> LogAcessosMemoria:
    return _log_acessos


def usar_banco(sessoes: sessionmaker[Session]) -> None:
    """Usuários, funções, avisos, anexos, e-mails e o log de acessos passam a ser lidos e
    gravados no banco (processos, pedidos e lojas: ver `create_app`)."""
    global _repo_usuarios, _repo_funcoes, _avisos, _anexos, _emails, _log_acessos
    from app.infra.registros_banco import AnexosSql, AvisosSql, CaixaEmailsSql, LogAcessosSql

    _repo_usuarios = RepositorioUsuariosSql(sessoes)
    _repo_funcoes = RepositorioFuncoesSql(sessoes)
    _avisos = AvisosSql(sessoes)
    _anexos = AnexosSql(sessoes)
    _emails = CaixaEmailsSql(sessoes)
    _log_acessos = LogAcessosSql(sessoes)


def get_repositorio_funcoes() -> RepositorioFuncoes:
    return _repo_funcoes


def get_repositorio_usuarios(settings: SettingsDep) -> RepositorioUsuarios:
    if settings.database_url is None and settings.ambiente != Ambiente.DESENVOLVIMENTO:
        # fora de dev, usuários só no banco
        raise BancoNaoConfigurado("Defina BPM_DATABASE_URL no .env")
    return _repo_usuarios


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def registrar_saida(request: Request, origem: str) -> None:
    dados: dict[str, Any] | None = request.session.get(CHAVE_SESSAO)
    if dados:
        _log_acessos.registrar(
            Acesso(dados["login"], dados["nome"], Resultado.SAIU, origem, _ip(request))
        )


def iniciar_sessao(
    request: Request,
    perfil: PerfilExterno,
    repo: RepositorioUsuarios,
    settings: Settings,
    origem: str = "Okta",
) -> UsuarioLogado:
    try:
        registro = repo.sincronizar(perfil)
    except AcessoRemovido as erro:
        _log_acessos.registrar(
            Acesso(perfil.login, perfil.nome, Resultado.BARRADO, origem, _ip(request))
        )
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Seu acesso foi removido. Fale com um admin do sistema."
        ) from erro
    usuario = UsuarioLogado(
        id=registro.id,
        login=registro.login,
        nome=registro.nome,
        email=registro.email,
        grupos=list(registro.grupos),
        eh_dev=registro.eh_admin(settings.grupo_dev),
        perfil=registro.perfil_efetivo(settings.grupo_dev),
        marcas=list(registro.marcas),
        lojas=list(registro.lojas),
    )
    request.session.clear()
    request.session[CHAVE_SESSAO] = usuario.model_dump()
    _log_acessos.registrar(
        Acesso(usuario.login, usuario.nome, Resultado.ENTROU, origem, _ip(request))
    )
    return usuario


def usuario_atual(request: Request) -> UsuarioLogado:
    dados: dict[str, Any] | None = request.session.get(CHAVE_SESSAO)
    if not dados:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar")
    try:
        return UsuarioLogado.model_validate(dados)
    except ValidationError:
        # Sessão de uma versão anterior do sistema: pede login de novo
        request.session.clear()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar") from None


def usuario_dev(usuario: Annotated[UsuarioLogado, Depends(usuario_atual)]) -> UsuarioLogado:
    if not usuario.eh_dev:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Acesso restrito aos desenvolvedores")
    return usuario


UsuarioDep = Annotated[UsuarioLogado, Depends(usuario_atual)]


def ver_homologacao(request: Request, settings: SettingsDep, usuario: UsuarioDep) -> bool:
    """Os admins testam a versão em homologação no Workspace; no modo produção ninguém a vê
    (a tela fica como produção: o processo continua como estava antes da alteração)."""
    return usuario.eh_dev and ambiente_exibido(request, settings) != Ambiente.PRODUCAO.value


VerHomologacaoDep = Annotated[bool, Depends(ver_homologacao)]


def em_producao(request: Request, settings: SettingsDep) -> bool:
    """A tela está como produção (de verdade ou no modo Produção): pedidos de teste da
    homologação não aparecem para ninguém."""
    return ambiente_exibido(request, settings) == Ambiente.PRODUCAO.value


EmProducaoDep = Annotated[bool, Depends(em_producao)]
RepoUsuariosDep = Annotated[RepositorioUsuarios, Depends(get_repositorio_usuarios)]
RepoFuncoesDep = Annotated[RepositorioFuncoes, Depends(get_repositorio_funcoes)]
LogAcessosDep = Annotated[LogAcessosMemoria, Depends(get_log_acessos)]
AvisosDep = Annotated[AvisosMemoria, Depends(get_avisos)]
AnexosDep = Annotated[AnexosMemoria, Depends(get_anexos)]
