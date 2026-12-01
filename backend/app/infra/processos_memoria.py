"""Protótipo: processos publicados e solicitações na memória da API."""

import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.construtor.definicao import Processo
from app.infra.usuarios import agora

_PALAVRAS_VAZIAS = {
    "a", "o", "as", "os", "de", "da", "do", "das", "dos", "para", "pra", "um", "uma",
    "e", "em", "no", "na", "com", "que", "quero", "preciso", "meu", "minha",
}  # fmt: skip


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sem_acento.lower()


def _termos(texto: str) -> list[str]:
    limpo = "".join(ch if ch.isalnum() else " " for ch in _normalizar(texto))
    return [t for t in limpo.split() if t not in _PALAVRAS_VAZIAS]


@dataclass
class Solicitacao:
    protocolo: str
    processo: str
    versao: int
    solicitante: str
    dados: dict[str, Any]
    situacao: str
    criada_em: datetime = field(default_factory=agora)


class RepositorioProcessosMemoria:
    def __init__(self, processos: list[Processo]) -> None:
        self._processos = {p.codigo: p for p in processos}
        self._solicitacoes: list[Solicitacao] = []
        self._proximo_protocolo = 510001

    # ----- processos -----

    def listar(self, busca: str = "") -> list[Processo]:
        termos = _termos(busca)
        if not termos:
            return sorted(self._processos.values(), key=lambda p: (p.area, p.nome))
        pontuados = []
        for p in self._processos.values():
            alvo = _normalizar(
                " ".join([p.codigo, p.codigo.replace(".", ""), p.nome, p.area, p.descricao])
                + " "
                + " ".join(p.palavras_busca)
            )
            pontos = sum(1 for t in termos if t in alvo)
            if pontos:
                pontuados.append((pontos, p))
        return [p for _, p in sorted(pontuados, key=lambda x: (-x[0], x[1].nome))]

    def obter(self, codigo: str) -> Processo | None:
        return self._processos.get(codigo)

    # ----- solicitações -----

    def criar_solicitacao(
        self, processo: Processo, solicitante: str, dados: dict[str, Any], situacao: str
    ) -> Solicitacao:
        s = Solicitacao(
            protocolo=str(self._proximo_protocolo),
            processo=processo.codigo,
            versao=processo.versao,
            solicitante=solicitante,
            dados=dados,
            situacao=situacao,
        )
        self._proximo_protocolo += 1
        self._solicitacoes.append(s)
        return s

    def solicitacoes_de(self, login: str) -> list[Solicitacao]:
        return [s for s in reversed(self._solicitacoes) if s.solicitante == login]
