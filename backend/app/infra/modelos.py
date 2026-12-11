"""Tabelas do schema bpm_lite.

Cada fase acrescenta as suas tabelas aqui e numa migração Alembic nova. Só tipos que servem ao
SQL Server e ao PostgreSQL (`infra/tipos.py`): Unicode (NVARCHAR no SQL Server), DataHoraUTC
(DATETIME2) e agora_utc() como valor padrão.
Fase 1: usuários e grupos, sincronizados do Okta a cada login.
Fase 1b: o resto da tela Usuários (acesso, subfunção, histórico) e as funções.
Fase 4: processos, versões, rascunhos e envios para produção.
Fase 5: pedidos, tarefas, histórico e chamadas de procedure.
Fase 6: avisos, anexos, e-mails, log de acessos e lojas do BPM.
"""

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    ForeignKey,
    Unicode,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infra.db import SCHEMA, Base
from app.infra.tipos import Binario, DataHoraUTC, agora_utc


class Usuario(Base):
    __tablename__ = "Usuario"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(Unicode(200), unique=True)
    nome: Mapped[str] = mapped_column(Unicode(200))
    email: Mapped[str | None] = mapped_column(Unicode(320))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())
    ultimo_login_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    # tela Usuários (fase 1b): acesso, subfunção e quem cadastrou (None = entrou pelo login)
    perfil: Mapped[str] = mapped_column(Unicode(20), server_default="usuario")
    marcas: Mapped[list[str] | None] = mapped_column(JSON)
    lojas: Mapped[list[str] | None] = mapped_column(JSON)
    cadastrado_por: Mapped[str | None] = mapped_column(Unicode(200))

    grupos: Mapped[list["Grupo"]] = relationship(secondary=f"{SCHEMA}.UsuarioGrupo")


class Grupo(Base):
    __tablename__ = "Grupo"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(Unicode(256), unique=True)
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())


class UsuarioGrupo(Base):
    __tablename__ = "UsuarioGrupo"

    usuario_id: Mapped[int] = mapped_column(
        ForeignKey(f"{SCHEMA}.Usuario.id", ondelete="CASCADE"), primary_key=True
    )
    grupo_id: Mapped[int] = mapped_column(
        ForeignKey(f"{SCHEMA}.Grupo.id", ondelete="CASCADE"), primary_key=True, index=True
    )


# Fase 1b (10/12/2026): o que a tela Usuários guarda, o histórico dela e as funções.
# marcas e lojas (a subfunção) são listas curtas de códigos: JSON (NVARCHAR(max) no SQL Server).


class UsuarioEvento(Base):
    """Histórico da tela Usuários: quem cadastrou, mudou o acesso, a subfunção, removeu."""

    __tablename__ = "UsuarioEvento"

    id: Mapped[int] = mapped_column(primary_key=True)
    em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())
    por: Mapped[str] = mapped_column(Unicode(200))
    alvo: Mapped[str] = mapped_column(Unicode(320))
    acao: Mapped[str] = mapped_column(Unicode(30))
    perfil: Mapped[str] = mapped_column(Unicode(20))
    marcas: Mapped[list[str] | None] = mapped_column(JSON)
    lojas: Mapped[list[str] | None] = mapped_column(JSON)


class FuncaoBanco(Base):
    """Função (papel nos processos): cada raia do desenho é uma função."""

    __tablename__ = "Funcao"

    id: Mapped[str] = mapped_column(Unicode(60), primary_key=True)
    nome: Mapped[str] = mapped_column(Unicode(60), unique=True)
    tem_subfuncao: Mapped[bool] = mapped_column(Boolean, server_default=false())
    criada_por: Mapped[str | None] = mapped_column(Unicode(200))
    criada_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())

    membros: Mapped[list["FuncaoMembro"]] = relationship(cascade="all, delete-orphan")


class FuncaoMembro(Base):
    __tablename__ = "FuncaoMembro"

    funcao_id: Mapped[str] = mapped_column(
        ForeignKey(f"{SCHEMA}.Funcao.id", ondelete="CASCADE"), primary_key=True
    )
    login: Mapped[str] = mapped_column(Unicode(200), primary_key=True, index=True)


# Fase 4 (10/12/2026): processos e versões. A definição de cada versão (etapas, formulário,
# desenho) é guardada inteira em JSON; versões publicadas e de homologação nunca mudam.


class ProcessoBanco(Base):
    """O processo: código, nome e área (da última definição salva) e a situação."""

    __tablename__ = "Processo"

    codigo: Mapped[str] = mapped_column(Unicode(20), primary_key=True)
    nome: Mapped[str] = mapped_column(Unicode(200))
    area: Mapped[str] = mapped_column(Unicode(100), server_default="")
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())
    # apagado: some das telas; fica só porque pedidos antigos citam o código
    apagado_por: Mapped[str | None] = mapped_column(Unicode(200))
    apagado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    # versão que está em homologação agora (só os admins a testam)
    versao_homologacao: Mapped[int | None]
    homologado_por: Mapped[str | None] = mapped_column(Unicode(200))
    homologado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)


class ProcessoVersao(Base):
    """Versão publicada (no ar ou anterior) ou que passou pela homologação; imutável."""

    __tablename__ = "ProcessoVersao"
    __table_args__ = (UniqueConstraint("codigo", "versao"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.Processo.codigo"))
    versao: Mapped[int]  # número interno, nunca repete; a pessoa vê o rótulo (5, 5.1…)
    definicao: Mapped[dict[str, Any]] = mapped_column(JSON)
    publicada: Mapped[bool] = mapped_column(Boolean, server_default=false())
    ordem_publicacao: Mapped[int | None]  # a última publicada é a que está no ar
    rotulo: Mapped[str | None] = mapped_column(Unicode(20))
    publicada_por: Mapped[str | None] = mapped_column(Unicode(200))
    publicada_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    homologada: Mapped[bool] = mapped_column(Boolean, server_default=false())


class ProcessoRascunho(Base):
    """O rascunho do construtor: a única coisa editável de um processo."""

    __tablename__ = "ProcessoRascunho"

    codigo: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.Processo.codigo"), primary_key=True)
    definicao: Mapped[dict[str, Any]] = mapped_column(JSON)
    salvo_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())


class EnvioProducao(Base):
    """Pedido para levar a versão de homologação para produção (2 verificações de admin)."""

    __tablename__ = "EnvioProducao"

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.Processo.codigo"), index=True)
    versao: Mapped[int]
    rotulo: Mapped[str] = mapped_column(Unicode(20))
    pedido_por: Mapped[str] = mapped_column(Unicode(200))
    pedido_em: Mapped[datetime] = mapped_column(DataHoraUTC)
    mudancas: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(Unicode(20))  # aguardando, aprovado, recusado, cancelado
    decidido_por: Mapped[str | None] = mapped_column(Unicode(200))
    decidido_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    motivo: Mapped[str] = mapped_column(Unicode(), server_default="")  # NVARCHAR(max)
    emails: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # e-mails do envio (aba Publicar)


# Fase 5 (10/12/2026): pedidos (Instancia), tarefas, histórico (Evento) e chamadas de procedure
# (ExecucaoAutomacao). No protótipo a API lê todos ao subir e grava os que mudaram depois de cada
# alteração (ver processos_banco.py); no MVP cada decisão vira uma transação com rowversion.


class InstanciaBanco(Base):
    """Cada pedido (protocolo)."""

    __tablename__ = "Instancia"

    protocolo: Mapped[str] = mapped_column(Unicode(20), primary_key=True)
    processo: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.Processo.codigo"), index=True)
    versao_processo: Mapped[int]
    solicitante: Mapped[str] = mapped_column(Unicode(200), index=True)
    dados: Mapped[dict[str, Any]] = mapped_column(JSON)  # o formulário preenchido
    criada_em: Mapped[datetime] = mapped_column(DataHoraUTC)
    status: Mapped[str] = mapped_column(Unicode(30))
    etapa_atual: Mapped[str | None] = mapped_column(Unicode(100))
    concluida_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    teste: Mapped[bool] = mapped_column(Boolean, server_default=false())  # da homologação
    inicio: Mapped[str | None] = mapped_column(Unicode(100))
    caminho: Mapped[list[str]] = mapped_column(JSON)  # etapas percorridas, em ordem
    atualizada_em: Mapped[datetime] = mapped_column(DataHoraUTC, server_default=agora_utc())


class TarefaBanco(Base):
    """Cada etapa humana de um pedido."""

    __tablename__ = "Tarefa"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)  # número do motor
    protocolo: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.Instancia.protocolo"), index=True)
    etapa_id: Mapped[str] = mapped_column(Unicode(100))
    titulo: Mapped[str] = mapped_column(Unicode(200))
    responsaveis: Mapped[list[str]] = mapped_column(JSON)  # logins
    responsavel_descricao: Mapped[str] = mapped_column(Unicode(300))
    criada_em: Mapped[datetime] = mapped_column(DataHoraUTC)
    prazo: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Unicode(20))  # aberta, concluida, cancelada, vencida
    decisao: Mapped[str | None] = mapped_column(Unicode(20))
    observacao: Mapped[str | None] = mapped_column(Unicode())
    concluida_por: Mapped[str | None] = mapped_column(Unicode(200))
    concluida_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    versao: Mapped[int]  # sobe a cada mudança (no MVP, rowversion)
    pegada_por: Mapped[str | None] = mapped_column(Unicode(200))
    pegada_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)


class EventoBanco(Base):
    """Histórico do pedido: enviado, tarefas, decisões, comentários, automações."""

    __tablename__ = "Evento"

    id: Mapped[int] = mapped_column(primary_key=True)
    protocolo: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.Instancia.protocolo"), index=True)
    ordem: Mapped[int]
    em: Mapped[datetime] = mapped_column(DataHoraUTC)
    tipo: Mapped[str] = mapped_column(Unicode(30))
    titulo: Mapped[str] = mapped_column(Unicode(300))
    detalhe: Mapped[str | None] = mapped_column(Unicode())
    usuario: Mapped[str | None] = mapped_column(Unicode(200))
    etapa_id: Mapped[str | None] = mapped_column(Unicode(100))


class ExecucaoAutomacao(Base):
    """Cada chamada de procedure de automação de um pedido."""

    __tablename__ = "ExecucaoAutomacao"

    id: Mapped[int] = mapped_column(primary_key=True)
    protocolo: Mapped[str] = mapped_column(ForeignKey(f"{SCHEMA}.Instancia.protocolo"), index=True)
    ordem: Mapped[int]
    em: Mapped[datetime] = mapped_column(DataHoraUTC)
    etapa_id: Mapped[str] = mapped_column(Unicode(100))
    etapa_titulo: Mapped[str] = mapped_column(Unicode(200))
    procedure: Mapped[str] = mapped_column(Unicode(256))
    parametros: Mapped[dict[str, Any]] = mapped_column(JSON)
    sucesso: Mapped[bool] = mapped_column(Boolean)
    linhas: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # o que a procedure devolveu
    erro: Mapped[str | None] = mapped_column(Unicode())
    duracao_ms: Mapped[int]


# Fase 6 (10/12/2026): o resto do protótipo. Com isto, o arquivo do protótipo não é mais usado.


class AvisoBanco(Base):
    """Avisos do sino (o Notificador "dentro do sistema")."""

    __tablename__ = "Aviso"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(Unicode(200), index=True)
    tipo: Mapped[str] = mapped_column(Unicode(30))
    titulo: Mapped[str] = mapped_column(Unicode(300))
    texto: Mapped[str] = mapped_column(Unicode())
    protocolo: Mapped[str] = mapped_column(Unicode(20))
    em: Mapped[datetime] = mapped_column(DataHoraUTC)
    lido: Mapped[bool] = mapped_column(Boolean, server_default=false())


class AnexoBanco(Base):
    """Arquivo anexado a um pedido (no protótipo, o conteúdo fica no próprio banco)."""

    __tablename__ = "Anexo"

    id: Mapped[str] = mapped_column(Unicode(40), primary_key=True)
    nome: Mapped[str] = mapped_column(Unicode(260))
    tipo: Mapped[str] = mapped_column(Unicode(100))
    conteudo: Mapped[bytes] = mapped_column(Binario)  # VARBINARY(max) / BYTEA
    enviado_por: Mapped[str] = mapped_column(Unicode(200))
    em: Mapped[datetime] = mapped_column(DataHoraUTC)


class EmailBanco(Base):
    """Cada e-mail do sistema, enviado ou simulado (Administração › E-mails)."""

    __tablename__ = "Email"

    id: Mapped[int] = mapped_column(primary_key=True)
    para: Mapped[list[dict[str, Any]]] = mapped_column(JSON)  # [{nome, email}]
    assunto: Mapped[str] = mapped_column(Unicode(300))
    texto: Mapped[str] = mapped_column(Unicode())
    protocolo: Mapped[str | None] = mapped_column(Unicode(20))
    link: Mapped[str | None] = mapped_column(Unicode(300))
    em: Mapped[datetime] = mapped_column(DataHoraUTC)
    situacao: Mapped[str] = mapped_column(Unicode(30))
    erro: Mapped[str | None] = mapped_column(Unicode(500))
    desviado_para: Mapped[str | None] = mapped_column(Unicode(320))


class AcessoBanco(Base):
    """Log de acessos: entradas, saídas e tentativas barradas."""

    __tablename__ = "Acesso"

    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(Unicode(200))
    nome: Mapped[str] = mapped_column(Unicode(200))
    resultado: Mapped[str] = mapped_column(Unicode(20))
    origem: Mapped[str] = mapped_column(Unicode(60))
    ip: Mapped[str | None] = mapped_column(Unicode(60))
    em: Mapped[datetime] = mapped_column(DataHoraUTC)


class LojaBanco(Base):
    """O que o BPM muda na lista de lojas: lojas criadas aqui (origem "bpm") e lojas da
    procedure com nome ou marca trocados ou apagadas (só no BPM; o banco da empresa não muda)."""

    __tablename__ = "Loja"

    codigo: Mapped[str] = mapped_column(Unicode(30), primary_key=True)
    origem: Mapped[str] = mapped_column(Unicode(10))  # "bpm" ou "sistema" (da procedure)
    nome: Mapped[str | None] = mapped_column(Unicode(80))
    marca: Mapped[str | None] = mapped_column(Unicode(60))
    apagada: Mapped[bool] = mapped_column(Boolean, server_default=false())
    criada_por: Mapped[str | None] = mapped_column(Unicode(200))
    criada_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)


class ProcedureCatalogoBanco(Base):
    """Fontes de dados: o que o BPM decidiu sobre cada procedure, view, tabela ou função do
    banco (habilitada, uso, descrição) e os parâmetros e colunas da última leitura."""

    __tablename__ = "ProcedureCatalogo"

    nome: Mapped[str] = mapped_column(Unicode(128), primary_key=True)
    habilitada: Mapped[bool] = mapped_column(Boolean, server_default=false())
    tipo: Mapped[str] = mapped_column(Unicode(20))  # lista, consulta, acao ou responsavel
    descricao: Mapped[str] = mapped_column(Unicode(300))
    parametros: Mapped[list[str]] = mapped_column(JSON)
    colunas: Mapped[list[str]] = mapped_column(JSON)
    alterado_por: Mapped[str | None] = mapped_column(Unicode(200))
    alterado_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
    lido_em: Mapped[datetime | None] = mapped_column(DataHoraUTC)
