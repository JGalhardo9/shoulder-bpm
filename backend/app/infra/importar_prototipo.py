"""Leva os usuários e as funções do arquivo do protótipo (dados/prototipo.pkl) para o banco.

Uso, com o banco no BPM_DATABASE_URL e as migrações aplicadas:

    uv run python -m app.infra.importar_prototipo

Só importa num banco vazio (sem usuários nem funções), para nunca misturar nem duplicar.
Sem o arquivo, leva as pessoas e funções de exemplo. Antes, guarda uma cópia do arquivo
(`prototipo-antes-do-banco.pkl`): ligado o banco, a API tira usuários e funções do arquivo.
"""

import shutil
import sys
from datetime import UTC, datetime

from sqlalchemy import func, select

from app.config import get_settings
from app.infra.db import fabrica_de_sessoes
from app.infra.exemplos import funcoes_exemplo, usuarios_exemplo
from app.infra.funcoes import RepositorioFuncoesMemoria
from app.infra.modelos import FuncaoBanco, FuncaoMembro, Grupo, Usuario, UsuarioEvento
from app.infra.persistencia import ArquivoDados
from app.infra.usuarios import RegistroUsuario, RepositorioUsuariosMemoria


def _sem_fuso(d: datetime | None) -> datetime | None:
    return d.astimezone(UTC).replace(tzinfo=None) if d is not None and d.tzinfo else d


def main() -> int:
    settings = get_settings()
    if settings.database_url is None:
        print("Defina BPM_DATABASE_URL (no .env ou no terminal).")
        return 1

    usuarios = RepositorioUsuariosMemoria(usuarios_exemplo())
    funcoes = RepositorioFuncoesMemoria(funcoes_exemplo())
    arquivo = ArquivoDados(
        settings.arquivo_dados, {"usuarios": lambda: usuarios, "funcoes": lambda: funcoes}
    )
    if arquivo.carregar():
        copia = arquivo.caminho.with_name("prototipo-antes-do-banco.pkl")
        shutil.copy2(arquivo.caminho, copia)
        print(f"Lido {arquivo.caminho} (cópia em {copia}).")
    else:
        print("Sem arquivo do protótipo: vão os dados de exemplo.")

    sessoes = fabrica_de_sessoes(settings.database_url.get_secret_value())
    with sessoes.begin() as s:
        if s.scalar(select(func.count()).select_from(Usuario)) or s.scalar(
            select(func.count()).select_from(FuncaoBanco)
        ):
            print("O banco já tem usuários ou funções: nada foi importado.")
            return 1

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
    print(
        f"Importados: {len(por_login)} usuários, {len(usuarios._eventos)} registros "
        f"do histórico e {len(funcoes.listar())} funções."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
