"""Configuração lida de variáveis de ambiente (prefixo BPM_) ou do arquivo .env.

Senhas e segredos nunca ficam no código nem no repositório.
"""

from enum import StrEnum
from functools import lru_cache

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SEGREDO_DEV = "segredo-apenas-para-desenvolvimento"


class Ambiente(StrEnum):
    DESENVOLVIMENTO = "dev"
    HOMOLOGACAO = "hml"
    PRODUCAO = "prod"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BPM_", env_file=".env", extra="ignore")

    ambiente: Ambiente = Ambiente.DESENVOLVIMENTO

    # Banco: URL SQLAlchemy, ex.:
    # mssql+pyodbc://usuario:senha@servidor/banco?driver=ODBC+Driver+18+for+SQL+Server
    database_url: SecretStr | None = None

    # Sessão (cookie assinado)
    session_secret: SecretStr = SecretStr(_SEGREDO_DEV)
    session_max_age_horas: int = 10

    # Okta (OIDC)
    okta_issuer: str | None = None  # ex.: https://empresa.okta.com/oauth2/default
    okta_client_id: str | None = None
    okta_client_secret: SecretStr | None = None

    # Grupo do AD dos desenvolvedores: único que acessa a área de Administração
    grupo_dev: str = "BPM-DEV"
    # Exportar dados da transação: só grava nas tabelas configuradas se for ligado de propósito.
    # No protótipo não há executor de verdade: a exportação é sempre simulada.
    exportacao_gravar: bool = False

    # Protótipo sem banco: arquivo local onde a API guarda os dados da memória (vazio = não guarda).
    # Só vale em dev e sem BPM_DATABASE_URL; a pasta dados/ fica fora do git.
    arquivo_dados: str = "dados/prototipo.pkl"

    # Login simulado: só existe em desenvolvimento, nunca em hml/prod
    dev_login_habilitado: bool = True
    # Logins que, no login simulado, entram como DEV (ex.: BPM_DEV_LOGIN_ADMINS=["admin","juliano"])
    dev_login_admins: list[str] = ["admin"]

    @model_validator(mode="after")
    def _exigir_segredos_fora_de_dev(self) -> "Settings":
        if self.ambiente != Ambiente.DESENVOLVIMENTO:
            if self.session_secret.get_secret_value() == _SEGREDO_DEV:
                raise ValueError("Defina BPM_SESSION_SECRET fora do ambiente de desenvolvimento")
            if not self.okta_configurado:
                raise ValueError("Okta é obrigatório fora do ambiente de desenvolvimento")
        return self

    @property
    def okta_configurado(self) -> bool:
        return bool(self.okta_issuer and self.okta_client_id and self.okta_client_secret)

    @property
    def guardar_em_arquivo(self) -> bool:
        return (
            self.ambiente == Ambiente.DESENVOLVIMENTO
            and self.database_url is None
            and bool(self.arquivo_dados)
        )

    @property
    def dev_login_ativo(self) -> bool:
        return self.ambiente == Ambiente.DESENVOLVIMENTO and self.dev_login_habilitado


@lru_cache
def get_settings() -> Settings:
    return Settings()
