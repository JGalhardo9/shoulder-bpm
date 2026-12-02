"""Protótipo: processos publicados, pedidos e tarefas na memória da API."""

import unicodedata
from datetime import datetime
from typing import Any

from app.construtor.definicao import Processo
from app.motor.motor import Instancia, Tarefa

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


class RepositorioProcessosMemoria:
    def __init__(self, processos: list[Processo]) -> None:
        self._processos = {p.codigo: p for p in processos}
        self._instancias: dict[str, Instancia] = {}
        self._proximo_protocolo = 510001
        self._proxima_tarefa = 1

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

    # ----- pedidos -----

    def nova_instancia(
        self, processo: Processo, solicitante: str, dados: dict[str, Any], agora: datetime
    ) -> Instancia:
        inst = Instancia(
            protocolo=str(self._proximo_protocolo),
            processo=processo.codigo,
            versao_processo=processo.versao,
            solicitante=solicitante,
            dados=dados,
            criada_em=agora,
        )
        self._proximo_protocolo += 1
        self._instancias[inst.protocolo] = inst
        return inst

    def novo_id_tarefa(self) -> int:
        tid = self._proxima_tarefa
        self._proxima_tarefa += 1
        return tid

    def instancia(self, protocolo: str) -> Instancia | None:
        return self._instancias.get(protocolo)

    def instancias_de(self, login: str) -> list[Instancia]:
        return sorted(
            (i for i in self._instancias.values() if i.solicitante == login),
            key=lambda i: i.criada_em,
            reverse=True,
        )

    def tarefas_abertas_de(self, login: str) -> list[tuple[Tarefa, Instancia]]:
        return [
            (t, i)
            for i in self._instancias.values()
            for t in i.tarefas
            if t.status == "aberta" and login in t.responsaveis
        ]

    def tarefa(self, tarefa_id: int) -> tuple[Tarefa, Instancia] | None:
        for i in self._instancias.values():
            for t in i.tarefas:
                if t.id == tarefa_id:
                    return t, i
        return None
