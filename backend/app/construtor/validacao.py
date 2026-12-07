"""Verificação de um processo antes de publicar.

Regras da especificação: toda etapa humana tem responsável e prazo; toda regra aponta para
etapas existentes; todo parâmetro de procedure está ligado; não há etapas sem saída nem
etapas que nunca são alcançadas; o formulário só usa campos e procedures que existem.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from app.construtor.definicao import Processo, TipoEtapa, TipoResponsavel
from app.exportacao.comandos import verificar as verificar_exportacao
from app.formularios.condicoes import CondicaoInvalida, campos_citados, validar
from app.formularios.esquema import Campo, TipoCampo

VALORES_DO_SISTEMA = {"$protocolo", "$solicitante"}
PARAMETROS_AUTOMATICOS = {"@chave_execucao"}

Erro = Callable[[str | None, str], None]
Catalogo = Mapping[str, "ProcedureInfo"]


@dataclass(frozen=True)
class ProcedureInfo:
    tipo: str  # lista, consulta, acao, responsavel
    parametros: tuple[str, ...]


@dataclass(frozen=True)
class Problema:
    onde: str  # "formulario", "etapas", "exportacao" ou "geral"
    item: str | None  # id do campo ou da etapa
    mensagem: str


def verificar(
    p: Processo,
    catalogo: Mapping[str, ProcedureInfo],
    funcoes: Mapping[str, int] | None = None,
) -> list[Problema]:
    """`funcoes`: id -> quantidade de membros (None = não conferir as funções)."""
    problemas: list[Problema] = []
    campos = _verificar_formulario(p, catalogo, problemas)
    _verificar_etapas(p, catalogo, campos, problemas, funcoes)
    problemas += [Problema("exportacao", item, msg) for item, msg in verificar_exportacao(p)]
    return problemas


# ---------- formulário ----------


def _verificar_formulario(
    p: Processo, catalogo: Mapping[str, ProcedureInfo], problemas: list[Problema]
) -> set[str]:
    def erro(campo: str | None, msg: str) -> None:
        problemas.append(Problema("formulario", campo, msg))

    todos = p.formulario.campos()
    ids = [c.id for c in todos]
    repetidos = {i for i in ids if ids.count(i) > 1}
    for i in sorted(repetidos):
        erro(i, f"Há dois componentes com o mesmo identificador (“{i}”). Apague um e crie de novo.")
    if not [c for c in todos if c.tipo != TipoCampo.INFORMATIVO]:
        erro(None, "O formulário ainda não tem nenhum campo: adicione pelo menos um componente.")
    for n, passo in enumerate(p.formulario.passos, start=1):
        if not passo.campos():
            nome = f"A aba {n} (“{passo.titulo}”)" if passo.titulo.strip() else f"A aba {n}"
            erro(None, f"{nome} está vazia: adicione um componente ou apague a aba.")

    existentes = set(ids)
    for c in todos:
        _verificar_campo(c, existentes, catalogo, erro)
        for col in c.colunas:
            if col.tipo == TipoCampo.LISTA:
                _verificar_lista(col, existentes, catalogo, erro, dono=c.id)
    return existentes


def _verificar_campo(c: Campo, existentes: set[str], catalogo: Catalogo, erro: Erro) -> None:
    nome = f"“{c.rotulo}”"
    if not c.rotulo.strip():
        erro(c.id, "Há um componente sem pergunta: escreva a pergunta dele.")
    if c.mostrar_quando is not None:
        try:
            validar(c.mostrar_quando)
        except CondicaoInvalida:
            erro(c.id, f"A condição para mostrar {nome} é inválida.")
        else:
            for citado in campos_citados(c.mostrar_quando) - existentes:
                erro(c.id, f"A condição de {nome} usa um campo que foi apagado (“{citado}”).")
            if c.id in campos_citados(c.mostrar_quando):
                erro(c.id, f"A condição de {nome} depende do próprio campo.")
    for n, regra in enumerate(c.valores_por_condicao, start=1):
        try:
            validar(regra.se)
        except CondicaoInvalida:
            erro(c.id, f"A regra {n} do valor de {nome} é inválida.")
            continue
        citados = campos_citados(regra.se)
        if not citados:
            erro(c.id, f"A regra {n} do valor de {nome} não diz de qual resposta depende.")
        for citado in citados - existentes:
            erro(c.id, f"A regra {n} do valor de {nome} usa um campo que foi apagado (“{citado}”).")
        if c.id in citados:
            erro(c.id, f"A regra {n} do valor de {nome} depende do próprio componente.")
        if c.tipo == TipoCampo.ESCOLHA_UNICA and regra.valor not in {o.valor for o in c.opcoes}:
            erro(c.id, f"A regra {n} de {nome} escolhe um valor que não está nas opções.")
    if c.tipo in (TipoCampo.ESCOLHA_UNICA, TipoCampo.ESCOLHA_MULTIPLA) and not c.opcoes:
        erro(c.id, f"O campo {nome} não tem opções.")
    if c.tipo == TipoCampo.TABELA and not c.colunas:
        erro(c.id, f"A tabela {nome} não tem colunas.")
    if c.tipo == TipoCampo.LISTA:
        _verificar_lista(c, existentes, catalogo, erro)
    if c.tipo == TipoCampo.CONSULTA:
        _verificar_lista(c, existentes, catalogo, erro, tipo="consulta")
    if c.tipo == TipoCampo.INFORMATIVO and not (c.texto or "").strip():
        erro(c.id, f"O texto informativo {nome} está vazio.")


def _verificar_lista(
    c: Campo,
    existentes: set[str],
    catalogo: Catalogo,
    erro: Erro,
    dono: str | None = None,
    tipo: str = "lista",
) -> None:
    alvo = dono or c.id
    nome = f"“{c.rotulo}”"
    oque = "A lista" if tipo == "lista" else "A consulta"
    if c.lista is None or not c.lista.procedure:
        erro(alvo, f"{oque} {nome} não tem procedure escolhida.")
        return
    info = catalogo.get(c.lista.procedure)
    if info is None:
        erro(alvo, f"A procedure {c.lista.procedure} não está liberada no catálogo.")
        return
    if info.tipo != tipo:
        erro(alvo, f"{c.lista.procedure} não é uma procedure de {tipo}.")
    for param in info.parametros:
        origem = c.lista.parametros.get(param)
        if param in PARAMETROS_AUTOMATICOS:
            continue
        if origem is None:
            erro(alvo, f"O parâmetro {param} de {nome} não está ligado a nenhum campo.")
        elif origem not in existentes:
            erro(alvo, f"O parâmetro {param} de {nome} usa um campo que foi apagado (“{origem}”).")
    for destino in c.lista.preenche.values():
        if destino not in existentes:
            erro(alvo, f"{oque} {nome} preenche um campo que foi apagado (“{destino}”).")


# ---------- etapas e setas ----------


def _verificar_etapas(
    p: Processo,
    catalogo: Mapping[str, ProcedureInfo],
    campos: set[str],
    problemas: list[Problema],
    funcoes: Mapping[str, int] | None = None,
) -> None:
    def erro(etapa: str | None, msg: str) -> None:
        problemas.append(Problema("etapas", etapa, msg))

    ids = [e.id for e in p.etapas]
    for i in sorted({i for i in ids if ids.count(i) > 1}):
        erro(i, f"Há duas etapas com o mesmo identificador (“{i}”). Apague uma e desenhe de novo.")
    existentes = set(ids)
    inicios = [e for e in p.etapas if e.tipo == TipoEtapa.INICIO]
    if len(inicios) != 1:
        erro(None, "O processo precisa ter exatamente uma etapa de início.")
    if not any(e.tipo == TipoEtapa.FIM for e in p.etapas):
        erro(None, "O processo precisa ter pelo menos uma etapa de fim.")
    for de, para in p.transicoes:
        if de not in existentes or para not in existentes:
            erro(
                None,
                "Há uma seta solta no desenho: ligue as duas pontas a etapas ou apague a seta.",
            )

    origens_validas = campos | VALORES_DO_SISTEMA
    for e in p.etapas:
        nome = f"“{e.titulo}”"
        if e.tipo in (TipoEtapa.APROVACAO, TipoEtapa.TAREFA):
            r = e.responsavel
            tipo = r.tipo_efetivo() if r else None
            if r is None or tipo is None:
                erro(
                    e.id,
                    f"A etapa {nome} não tem responsável: coloque-a numa função.",
                )
            elif tipo == TipoResponsavel.PROCEDURE:
                if not r.procedure:
                    erro(e.id, f"A etapa {nome} não diz qual procedure define o responsável.")
                else:
                    _parametros(
                        e.id,
                        nome,
                        r.procedure,
                        r.parametros,
                        "responsavel",
                        catalogo,
                        origens_validas,
                        erro,
                    )
            elif tipo == TipoResponsavel.FUNCAO:
                if not r.funcao:
                    erro(e.id, f"A etapa {nome} está numa função sem nada escolhido.")
                elif funcoes is not None and r.funcao not in funcoes:
                    erro(e.id, f"A etapa {nome} usa uma função que foi apagada.")
                elif funcoes is not None and not funcoes[r.funcao]:
                    erro(e.id, f"A função “{r.descricao}” não tem ninguém: adicione pessoas.")
                if r.campo_loja and r.campo_loja not in campos:
                    erro(
                        e.id,
                        f"A função “{r.descricao}” pega a loja do campo “{r.campo_loja}”, "
                        "que não existe.",
                    )
            elif tipo == TipoResponsavel.GRUPO and not (r.grupo or "").strip():
                erro(e.id, f"A etapa {nome} não diz qual grupo do AD é o responsável.")
            elif tipo == TipoResponsavel.USUARIOS and not r.usuarios:
                erro(e.id, f"A etapa {nome} não tem nenhuma pessoa escolhida como responsável.")
            elif tipo == TipoResponsavel.GERENTE_LOJA:
                if not r.campo_loja:
                    erro(e.id, f"A etapa {nome} não diz em qual campo está a loja do pedido.")
                elif r.campo_loja not in campos:
                    erro(e.id, f"A etapa {nome} usa o campo “{r.campo_loja}”, que não existe.")
        if e.tipo == TipoEtapa.AUTOMACAO:
            if not e.procedure:
                erro(e.id, f"A automação {nome} não tem procedure escolhida.")
            else:
                _parametros(
                    e.id, nome, e.procedure, e.parametros, "acao", catalogo, origens_validas, erro
                )
        if e.tipo == TipoEtapa.REGRA:
            try:
                validar(e.se)
            except CondicaoInvalida:
                erro(e.id, f"A condição da regra {nome} é inválida.")
            if e.se is None:
                erro(e.id, f"A regra {nome} não tem condição.")
            else:
                for citado in campos_citados(e.se) - campos:
                    erro(e.id, f"A regra {nome} usa o campo “{citado}”, que não existe.")
            for lado, destino in (("Sim", e.entao), ("Não", e.senao)):
                if not destino:
                    erro(e.id, f"A regra {nome} não diz para onde ir quando a resposta é {lado}.")
                elif destino not in existentes:
                    erro(e.id, f"A regra {nome} aponta para uma etapa que não existe.")
        if e.tipo != TipoEtapa.FIM and not p.saidas(e.id):
            erro(e.id, f"A etapa {nome} não tem saída: ligue-a à próxima etapa.")
        if e.tipo == TipoEtapa.FIM and p.saidas(e.id) and p.transicoes:
            erro(e.id, f"A etapa de fim {nome} não pode ter seta saindo.")

    if len(inicios) == 1:
        alcancadas = _alcancaveis(p, inicios[0].id)
        for e in p.etapas:
            if e.id not in alcancadas:
                erro(e.id, f"A etapa “{e.titulo}” nunca é alcançada a partir do início.")


def _parametros(
    etapa_id: str,
    nome: str,
    procedure: str,
    ligados: Mapping[str, str],
    tipo_esperado: str,
    catalogo: Catalogo,
    origens_validas: set[str],
    erro: Erro,
) -> None:
    info = catalogo.get(procedure)
    if info is None:
        erro(etapa_id, f"A procedure {procedure} da etapa {nome} não está liberada no catálogo.")
        return
    if info.tipo != tipo_esperado:
        erro(etapa_id, f"{procedure} não serve para esta etapa (é do tipo {info.tipo}).")
    for param in info.parametros:
        if param in PARAMETROS_AUTOMATICOS:
            continue
        origem = ligados.get(param)
        if origem is None:
            erro(etapa_id, f"O parâmetro {param} da etapa {nome} não está ligado.")
        elif origem not in origens_validas:
            erro(etapa_id, f"O parâmetro {param} da etapa {nome} usa “{origem}”, que não existe.")
    for param in set(ligados) - set(info.parametros):
        erro(etapa_id, f"{procedure} não tem o parâmetro {param}.")


def _alcancaveis(p: Processo, inicio: str) -> set[str]:
    vistos: set[str] = set()
    fila = [inicio]
    while fila:
        atual = fila.pop()
        if atual in vistos or p.etapa(atual) is None:
            continue
        vistos.add(atual)
        fila.extend(p.saidas(atual))
    return vistos
