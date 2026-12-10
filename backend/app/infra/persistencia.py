"""Protótipo: guarda os dados da memória num arquivo local, para não perder tudo ao reiniciar a API.

Só vale em desenvolvimento e sem banco. O arquivo fica na máquina (pasta `dados/`, fora do git)
e é escrito pela própria API depois de cada alteração. No MVP isso sai: os dados vão para o
schema `bpm_lite`.

Cada repositório em memória diz o que guardar no atributo `_PERSISTIR` (nomes dos seus atributos).
O formato é pickle porque os objetos são dataclasses e modelos Pydantic com datas; o arquivo só é
lido se foi escrito por esta mesma API.
"""

import logging
import os
import pickle
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

_VERSAO_FORMATO = 1


class ArquivoDados:
    def __init__(self, caminho: str | Path, objetos: dict[str, Callable[[], Any]]) -> None:
        """`objetos`: nome → função que devolve o repositório atual (os testes os trocam)."""
        self.caminho = Path(caminho)
        self._objetos = objetos
        self._trava = threading.Lock()
        # o que está no arquivo e este processo não usa (ex.: usuários, ou os processos sem os
        # pedidos, com o banco ligado) é regravado como estava: desligar o banco volta ao de antes
        self._outros: dict[str, dict[str, Any]] = {}

    def _repos(self) -> dict[str, Any]:
        return {nome: pegar() for nome, pegar in self._objetos.items()}

    def salvar(self) -> None:
        estado = dict(self._outros)
        for nome, repo in self._repos().items():
            proprio = {attr: getattr(repo, attr) for attr in repo._PERSISTIR}
            estado[nome] = {**self._outros.get(nome, {}), **proprio}
        with self._trava:
            self.caminho.parent.mkdir(parents=True, exist_ok=True)
            temporario = self.caminho.with_suffix(".tmp")
            with temporario.open("wb") as f:
                pickle.dump({"versao": _VERSAO_FORMATO, "estado": estado}, f)
            os.replace(temporario, self.caminho)  # troca de uma vez: nunca fica pela metade

    def carregar(self) -> bool:
        """Devolve True se havia um arquivo e ele foi lido; senão os exemplos continuam."""
        if not self.caminho.exists():
            return False
        try:
            with self.caminho.open("rb") as f:
                conteudo = pickle.load(f)  # noqa: S301 - arquivo escrito por esta API, local
            if conteudo.get("versao") != _VERSAO_FORMATO:
                raise ValueError("formato diferente")
            estado: dict[str, dict[str, Any]] = conteudo["estado"]
        except Exception:
            log.exception("Não deu para ler %s; seguindo com os dados de exemplo", self.caminho)
            return False
        repos = self._repos()
        self._outros = {}
        for nome, partes in estado.items():
            usados = repos[nome]._PERSISTIR if nome in repos else ()
            sobra = {attr: valor for attr, valor in partes.items() if attr not in usados}
            if sobra:
                self._outros[nome] = sobra
        for nome, repo in repos.items():
            for attr, valor in estado.get(nome, {}).items():
                if attr in repo._PERSISTIR:
                    setattr(repo, attr, valor)
        log.info("Dados do protótipo lidos de %s", self.caminho)
        return True
