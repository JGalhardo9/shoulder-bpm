from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_repositorio_usuarios
from app.config import Ambiente, Settings, get_settings
from app.infra.usuarios import PerfilExterno
from app.main import create_app


class RepositorioUsuariosMemoria:
    def __init__(self) -> None:
        self.perfis: dict[str, PerfilExterno] = {}
        self._ids: dict[str, int] = {}

    def sincronizar(self, perfil: PerfilExterno) -> int:
        self.perfis[perfil.login] = perfil
        return self._ids.setdefault(perfil.login, len(self._ids) + 1)


@pytest.fixture
def repo() -> RepositorioUsuariosMemoria:
    return RepositorioUsuariosMemoria()


def _cliente(settings: Settings, repo: RepositorioUsuariosMemoria) -> Iterator[TestClient]:
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_repositorio_usuarios] = lambda: repo
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def cliente(repo: RepositorioUsuariosMemoria) -> Iterator[TestClient]:
    yield from _cliente(Settings(ambiente=Ambiente.DESENVOLVIMENTO, _env_file=None), repo)


@pytest.fixture
def cliente_producao(repo: RepositorioUsuariosMemoria) -> Iterator[TestClient]:
    settings = Settings(
        ambiente=Ambiente.PRODUCAO,
        session_secret="segredo-de-teste-producao",
        okta_issuer="https://exemplo.okta.com/oauth2/default",
        okta_client_id="cliente",
        okta_client_secret="segredo",
        _env_file=None,
    )
    yield from _cliente(settings, repo)
