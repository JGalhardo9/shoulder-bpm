"""Leva do arquivo do protótipo (dados/prototipo.pkl) para o banco o que já mora no banco:
usuários, funções e processos (versões, rascunhos, homologação e envios para produção).
Os pedidos continuam no arquivo.

Uso, com o banco no BPM_DATABASE_URL e as migrações aplicadas:

    uv run python -m app.infra.importar_prototipo

Cada parte só é importada se a sua tabela estiver vazia, para nunca misturar nem duplicar.
Sem o arquivo, vão os dados de exemplo. Antes, guarda uma cópia do arquivo com a data.
"""

import shutil
import sys
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.construtor.definicao import Processo
from app.infra.db import fabrica_de_sessoes
from app.infra.exemplos import funcoes_exemplo, processos_exemplo, usuarios_exemplo
from app.infra.funcoes import RepositorioFuncoesMemoria
from app.infra.modelos import (
    EnvioProducao,
    FuncaoBanco,
    FuncaoMembro,
    Grupo,
    ProcessoBanco,
    ProcessoRascunho,
    ProcessoVersao,
    Usuario,
    UsuarioEvento,
)
from app.infra.persistencia import ArquivoDados
from app.infra.processos_memoria import RepositorioProcessosMemoria
from app.infra.usuarios import RegistroUsuario, RepositorioUsuariosMemoria


def _sem_fuso(d: datetime | None) -> datetime | None:
    return d.astimezone(UTC).replace(tzinfo=None) if d is not None and d.tzinfo else d


def _vazia(s: Session, tabela: Any) -> bool:
    return not s.scalar(select(func.count()).select_from(tabela))


def _usuarios(s: Session, usuarios: RepositorioUsuariosMemoria) -> str:
    # mesmo login duas vezes (um removido e outro que voltou): fica o ativo, depois o mais novo
    por_login: dict[str, RegistroUsuario] = {}
    for r in sorted(usuarios._usuarios.values(), key=lambda r: (r.ativo, r.id)):
        por_login[r.login.lower()] = r
    grupos: dict[str, Grupo] = {}
    for r in sorted(por_login.values(), key=lambda r: r.id):
        s.add(
            Usuario(
                login=r.login,
                nome=r.nome,
                email=r.email,
                ativo=r.ativo,
                criado_em=_sem_fuso(r.criado_em),
                ultimo_login_em=_sem_fuso(r.ultimo_login_em),
                perfil=str(r.perfil),
                marcas=list(r.marcas),
                lojas=list(r.lojas),
                cadastrado_por=r.cadastrado_por,
                grupos=[grupos.setdefault(g, Grupo(nome=g)) for g in sorted(set(r.grupos))],
            )
        )
    for e in usuarios._eventos:  # do mais antigo ao mais novo, como foram acontecendo
        s.add(
            UsuarioEvento(
                em=_sem_fuso(e.em),
                por=e.por,
                alvo=e.alvo,
                acao=e.acao,
                perfil=str(e.perfil),
                marcas=list(e.marcas),
                lojas=list(e.lojas),
            )
        )
    return f"{len(por_login)} usuários e {len(usuarios._eventos)} registros do histórico"


def _funcoes(s: Session, funcoes: RepositorioFuncoesMemoria) -> str:
    for f in funcoes.listar():
        s.add(
            FuncaoBanco(
                id=f.id,
                nome=f.nome,
                tem_subfuncao=f.tem_subfuncao,
                criada_por=f.criada_por,
                criada_em=_sem_fuso(f.criada_em),
                membros=[FuncaoMembro(login=m) for m in sorted(set(f.membros))],
            )
        )
    return f"{len(funcoes.listar())} funções"


def _json(p: Processo) -> dict[str, Any]:
    return p.model_dump(mode="json", by_alias=True)


def _processos(s: Session, r: RepositorioProcessosMemoria) -> str:
    codigos = set(r._versoes) | set(r._rascunhos) | set(r._homologacao) | set(r._excluidos)
    nversoes = 0
    for codigo in sorted(codigos):
        publicadas = r._versoes.get(codigo, [])
        homologadas = r._homologadas.get(codigo, [])
        rascunho = r._rascunhos.get(codigo)
        atual = rascunho or r._homologacao.get(codigo) or (publicadas or homologadas)[-1]
        apagado = r._excluidos.get(codigo)
        homologacao = r._homologacao.get(codigo)
        homologado = r._homologado_em.get(codigo)
        s.add(
            ProcessoBanco(
                codigo=codigo,
                nome=atual.nome,
                area=atual.area,
                apagado_por=apagado.por if apagado else None,
                apagado_em=_sem_fuso(apagado.em) if apagado else None,
                versao_homologacao=homologacao.versao if homologacao else None,
                homologado_por=homologado.por if homologacao and homologado else None,
                homologado_em=_sem_fuso(homologado.em) if homologacao and homologado else None,
            )
        )
        s.flush()  # o processo antes das versões (chave estrangeira)
        versoes: dict[int, ProcessoVersao] = {}
        publicacoes = {x.versao: x for x in r._publicacoes.get(codigo, [])}
        for ordem, p in enumerate(publicadas, start=1):
            pub = publicacoes.get(p.versao)
            versoes[p.versao] = ProcessoVersao(
                codigo=codigo,
                versao=p.versao,
                definicao=_json(p),
                publicada=True,
                ordem_publicacao=ordem,
                rotulo=r._rotulos.get(codigo, {}).get(p.versao),
                publicada_por=pub.por if pub else None,
                publicada_em=_sem_fuso(pub.em) if pub else None,
                homologada=False,
            )
        for p in homologadas:
            v = versoes.get(p.versao)
            if v is None:
                v = versoes[p.versao] = ProcessoVersao(
                    codigo=codigo, versao=p.versao, definicao=_json(p), publicada=False
                )
            v.homologada = True
        s.add_all(versoes.values())
        nversoes += len(versoes)
        if rascunho is not None:
            s.add(ProcessoRascunho(codigo=codigo, definicao=_json(rascunho)))
        for e in r._envios.get(codigo, []):
            s.add(
                EnvioProducao(
                    codigo=codigo,
                    versao=e.versao,
                    rotulo=e.rotulo,
                    pedido_por=e.pedido_por,
                    pedido_em=_sem_fuso(e.pedido_em),
                    mudancas=list(e.mudancas),
                    status=e.status,
                    decidido_por=e.decidido_por,
                    decidido_em=_sem_fuso(e.decidido_em),
                    motivo=e.motivo,
                    emails=[
                        {
                            "para": m.para,
                            "assunto": m.assunto,
                            "texto": m.texto,
                            "em": m.em.isoformat(),
                        }
                        for m in e.emails
                    ],
                )
            )
    return f"{len(codigos)} processos ({nversoes} versões)"


def main() -> int:
    settings = get_settings()
    if settings.database_url is None:
        print("Defina BPM_DATABASE_URL (no .env ou no terminal).")
        return 1

    usuarios = RepositorioUsuariosMemoria(usuarios_exemplo())
    funcoes = RepositorioFuncoesMemoria(funcoes_exemplo())
    processos = RepositorioProcessosMemoria(processos_exemplo())
    arquivo = ArquivoDados(
        settings.arquivo_dados,
        {"usuarios": lambda: usuarios, "funcoes": lambda: funcoes, "processos": lambda: processos},
    )
    if arquivo.carregar():
        data = datetime.now().strftime("%Y%m%d-%H%M%S")
        copia = arquivo.caminho.with_name(f"prototipo-antes-do-banco-{data}.pkl")
        shutil.copy2(arquivo.caminho, copia)
        print(f"Lido {arquivo.caminho} (cópia em {copia}).")
    else:
        print("Sem arquivo do protótipo: vão os dados de exemplo.")

    sessoes = fabrica_de_sessoes(settings.database_url.get_secret_value())
    with sessoes.begin() as s:  # tudo ou nada
        feitos: list[str] = []
        partes: list[tuple[Any, Callable[[], str]]] = [
            (Usuario, lambda: _usuarios(s, usuarios)),
            (FuncaoBanco, lambda: _funcoes(s, funcoes)),
            (ProcessoBanco, lambda: _processos(s, processos)),
        ]
        for tabela, importar in partes:
            if _vazia(s, tabela):
                feitos.append(importar())
            else:
                print(f"{tabela.__tablename__}: o banco já tem dados, ficou como estava.")
    print("Importados: " + (", ".join(feitos) if feitos else "nada") + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
