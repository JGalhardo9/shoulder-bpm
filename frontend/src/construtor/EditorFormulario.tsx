import { Eye, GripVertical, PencilRuler, Plus, Trash2, X } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import type { Foco } from "../pages/ConstrutorEditor";
import { Segmentado } from "@/components/ui/escolhas";
import { api, type Campo, type Condicao, type ProcedureCatalogo, type Processo, type TipoCampo } from "../api";
import CampoFormulario from "../formulario/CampoFormulario";
import { aplicarValores, visivel, type Respostas } from "../formulario/condicoes";
import { LigacaoParametros } from "./LigacaoParametros";
import { idUnico, ligarParametros, slug, todosCampos } from "./util";

const TIPOS: { tipo: TipoCampo; rotulo: string }[] = [
  { tipo: "texto", rotulo: "Texto curto" },
  { tipo: "texto_longo", rotulo: "Texto longo" },
  { tipo: "numero", rotulo: "Número" },
  { tipo: "data", rotulo: "Data" },
  { tipo: "escolha_unica", rotulo: "Escolha única" },
  { tipo: "escolha_multipla", rotulo: "Escolha múltipla" },
  { tipo: "lista", rotulo: "Lista de procedure" },
  { tipo: "anexo", rotulo: "Anexo" },
  { tipo: "tabela", rotulo: "Tabela de itens" },
  { tipo: "informativo", rotulo: "Texto informativo" },
  { tipo: "consulta", rotulo: "Consulta (botão com procedure)" },
];
const MOLA = { type: "spring", stiffness: 500, damping: 38 } as const;
const ROTULO_TIPO = Object.fromEntries(TIPOS.map((t) => [t.tipo, t.rotulo]));

type Caminho = { passo: number; secao: number; campo: number };
/** O que está sendo arrastado na estrutura: um passo inteiro ou uma seção (só troca dentro do passo). */
type Arrasto = { tipo: "passo"; passo: number } | { tipo: "secao"; passo: number; secao: number } | ({ tipo: "campo" } & Caminho);

/** Tira o item de `de` e coloca na posição `para`. */
function moverItem<T>(lista: T[], de: number, para: number) {
  const [item] = lista.splice(de, 1);
  lista.splice(para, 0, item);
}

function novoCampo(tipo: TipoCampo, existentes: Set<string>): Campo {
  const rotulo = tipo === "consulta" ? "Consultar" : `Novo ${ROTULO_TIPO[tipo].toLowerCase()}`;
  return {
    id: idUnico(slug(rotulo), existentes), tipo, rotulo, ajuda: null, obrigatorio: false,
    somenteLeitura: false, padrao: null, largura: tipo === "tabela" || tipo === "informativo" ? 3 : 1,
    opcoes: tipo.startsWith("escolha") ? [{ valor: "sim", rotulo: "Sim" }, { valor: "nao", rotulo: "Não" }] : [],
    lista: tipo === "lista" || tipo === "consulta" ? { procedure: "", parametros: {}, preenche: {} } : null,
    mostrarQuando: null, texto: tipo === "informativo" ? "Escreva aqui a orientação." : null,
    colunas: tipo === "tabela" ? [{ ...novoCampoSimples("Coluna 1"), id: "coluna_1" }] : [],
  };
}

function novoCampoSimples(rotulo: string): Campo {
  return {
    id: slug(rotulo), tipo: "texto", rotulo, ajuda: null, obrigatorio: false, somenteLeitura: false,
    padrao: null, largura: 1, opcoes: [], lista: null, mostrarQuando: null, texto: null, colunas: [],
  };
}

interface Props {
  processo: Processo;
  catalogo: ProcedureCatalogo[];
  idsComProblema: Set<string>;
  /** Levar até um campo apontado por um aviso. */
  foco?: Foco;
  aoMudar: (p: Processo) => void;
}

export default function EditorFormulario({ processo, catalogo, idsComProblema, foco, aoMudar }: Props) {
  const [modo, setModo] = useState<"montar" | "previa">("montar");
  const [sel, setSel] = useState<Caminho | null>(null);
  const [idsNovos, setIdsNovos] = useState<Set<string>>(new Set());
  const [passoPrevia, setPassoPrevia] = useState(0);
  const passos = processo.formulario.passos;
  const [arrasto, setArrasto] = useState<Arrasto | null>(null);
  const [alvo, setAlvo] = useState<Arrasto | null>(null);
  /** Onde o componente arrastado vai cair: bloco e posição (antes do componente de índice `campo`). */
  const [destinoCampo, setDestinoCampo] = useState<Caminho | null>(null);

  // chaves estáveis de passos e seções, para animar a troca de lugar (passos e seções não têm id)
  const chaves = useRef<{ passos: string[]; secoes: string[][]; n: number }>({ passos: [], secoes: [], n: 0 });
  const k = chaves.current;
  const nova = () => `k${k.n++}`;
  k.passos.length = Math.min(k.passos.length, passos.length);
  k.secoes.length = Math.min(k.secoes.length, passos.length);
  passos.forEach((p, pi) => {
    k.passos[pi] ??= nova();
    const ss = (k.secoes[pi] ??= []);
    ss.length = Math.min(ss.length, p.secoes.length);
    p.secoes.forEach((_s, si) => { ss[si] ??= nova(); });
  });

  // um aviso apontou um campo: seleciona, rola até ele e pisca
  useEffect(() => {
    if (!foco?.n) return;
    setModo("montar");
    if (!foco.item) return;
    passos.forEach((passo, pi) => passo.secoes.forEach((secao, si) => secao.campos.forEach((c, ci) => {
      if (c.id !== foco.item) return;
      setSel({ passo: pi, secao: si, campo: ci });
      setPassoPrevia(pi);
      window.setTimeout(() => {
        const el = document.querySelector(`[data-campo="${CSS.escape(c.id)}"]`);
        el?.scrollIntoView({ behavior: "smooth", block: "center" });
        el?.classList.remove("piscar");
        void (el as HTMLElement | null)?.offsetWidth;
        el?.classList.add("piscar");
      }, 60);
    })));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [foco?.n]);

  // arrastando perto da borda da tela: a página rola junto
  useEffect(() => {
    if (!arrasto) return;
    let y = -1;
    let quadro = 0;
    const aoMover = (e: DragEvent) => { y = e.clientY; };
    const rolar = () => {
      const borda = 90;
      if (y >= 0 && y < borda) window.scrollBy(0, -Math.ceil((borda - y) / 4));
      else if (y > window.innerHeight - borda) window.scrollBy(0, Math.ceil((y - (window.innerHeight - borda)) / 4));
      quadro = requestAnimationFrame(rolar);
    };
    document.addEventListener("dragover", aoMover, true);
    quadro = requestAnimationFrame(rolar);
    return () => { document.removeEventListener("dragover", aoMover, true); cancelAnimationFrame(quadro); };
  }, [arrasto]);
  const [respostasPrevia, setRespostasPrevia] = useState<Respostas>({});
  const ids = new Set(todosCampos(processo).map((c) => c.id));

  const alterar = (fn: (p: Processo) => void) => {
    const copia = structuredClone(processo);
    fn(copia);
    aoMudar(copia);
  };

  const campoSel = sel ? passos[sel.passo]?.secoes[sel.secao]?.campos[sel.campo] : undefined;
  const mudarCampo = (m: Partial<Campo>) => {
    if (!sel || !campoSel) return;
    // campo criado nesta edição: o id (usado nas procedures e na exportação) segue a pergunta
    if (m.rotulo !== undefined && idsNovos.has(campoSel.id) && m.rotulo.trim()) {
      const outros = new Set([...ids].filter((i) => i !== campoSel.id));
      const novoId = idUnico(slug(m.rotulo), outros);
      if (novoId !== campoSel.id) {
        const renomeado = renomearCampo(processo, campoSel.id, novoId);
        const lista = renomeado.formulario.passos[sel.passo].secoes[sel.secao].campos;
        lista[sel.campo] = { ...lista[sel.campo], ...m, id: novoId };
        setIdsNovos((s) => new Set([...s].filter((i) => i !== campoSel.id)).add(novoId));
        aoMudar(renomeado);
        return;
      }
    }
    alterar((p) => {
      const lista = p.formulario.passos[sel.passo].secoes[sel.secao].campos;
      lista[sel.campo] = { ...lista[sel.campo], ...m };
    });
  };

  /** Leva o componente de `de` para a posição `para` (pode ser outro bloco ou outra aba). */
  const moverCampo = (de: Caminho, para: Caminho) => {
    const mesmoBloco = de.passo === para.passo && de.secao === para.secao;
    const posicao = mesmoBloco && de.campo < para.campo ? para.campo - 1 : para.campo;
    if (mesmoBloco && posicao === de.campo) return;
    alterar((p) => {
      const [campo] = p.formulario.passos[de.passo].secoes[de.secao].campos.splice(de.campo, 1);
      p.formulario.passos[para.passo].secoes[para.secao].campos.splice(posicao, 0, campo);
    });
    setSel({ passo: para.passo, secao: para.secao, campo: posicao });
    setPassoPrevia(para.passo);
  };

  const remover = (c: Caminho) => {
    alterar((p) => p.formulario.passos[c.passo].secoes[c.secao].campos.splice(c.campo, 1));
    setSel(null);
  };

  /** Componente novo nasce como texto curto; o tipo é escolhido depois, no painel "Componente". */
  const adicionarCampo = (passo: number, secao: number) => {
    const campos = passos[passo].secoes[secao].campos;
    const campo = { ...novoCampo("texto", ids), id: idUnico(slug("Novo componente"), ids), rotulo: "Novo componente" };
    setIdsNovos((s) => new Set(s).add(campo.id));
    alterar((p) => p.formulario.passos[passo].secoes[secao].campos.push(campo));
    setSel({ passo, secao, campo: campos.length });
    setPassoPrevia(passo);
  };

  const aceita = (a: Arrasto) =>
    arrasto !== null && arrasto.tipo === a.tipo && arrasto.passo === (a.tipo === "secao" ? a.passo : arrasto.passo)
    && !(arrasto.tipo === "passo" ? arrasto.passo === a.passo : arrasto.tipo === "secao" && a.tipo === "secao" && arrasto.secao === a.secao);
  const ehAlvo = (a: Arrasto) =>
    alvo !== null && alvo.tipo === a.tipo && alvo.passo === a.passo
    && (a.tipo === "passo" || (alvo.tipo === "secao" && alvo.secao === a.secao));
  const fimArrasto = () => { setArrasto(null); setAlvo(null); setDestinoCampo(null); };
  const soltar = (a: Arrasto) => {
    if (!arrasto || !aceita(a)) return fimArrasto();
    alterar((p) => {
      if (arrasto.tipo === "passo") {
        moverItem(p.formulario.passos, arrasto.passo, a.passo);
        moverItem(k.passos, arrasto.passo, a.passo);
        moverItem(k.secoes, arrasto.passo, a.passo);
      } else if (a.tipo === "secao") {
        moverItem(p.formulario.passos[a.passo].secoes, arrasto.secao, a.secao);
        moverItem(k.secoes[a.passo], arrasto.secao, a.secao);
      }
    });
    setSel(null);
    if (arrasto.tipo === "passo") setPassoPrevia(0);
    fimArrasto();
  };
  /** Eventos de quem recebe o arrasto (passo ou seção). */
  const recebe = (a: Arrasto) => ({
    onDragOver: (e: React.DragEvent) => {
      if (arrasto?.tipo === "campo" && a.tipo === "secao") { // componente sobre o bloco (fora da lista): vai para o fim
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer.dropEffect = "move";
        const fim = passos[a.passo].secoes[a.secao].campos.length;
        if (destinoCampo?.passo !== a.passo || destinoCampo.secao !== a.secao || destinoCampo.campo !== fim)
          setDestinoCampo({ passo: a.passo, secao: a.secao, campo: fim });
        return;
      }
      if (!arrasto || arrasto.tipo !== a.tipo) return; // deixa o passo de fora tratar
      e.stopPropagation();
      if (!aceita(a)) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
      if (!ehAlvo(a)) setAlvo(a);
    },
    onDrop: (e: React.DragEvent) => {
      if (arrasto?.tipo === "campo" && a.tipo === "secao") {
        e.preventDefault();
        e.stopPropagation();
        if (destinoCampo) moverCampo(arrasto, destinoCampo);
        return fimArrasto();
      }
      if (!arrasto || arrasto.tipo !== a.tipo) return;
      e.preventDefault();
      e.stopPropagation();
      soltar(a);
    },
  });
  /** A alça: arrasta o bloco inteiro (`bloco` é o elemento que aparece como imagem). */
  const alca = (a: Arrasto, rotulo: string) => ({
    draggable: true,
    title: "Arraste para mudar a ordem",
    "aria-label": rotulo,
    onDragStart: (e: React.DragEvent<HTMLSpanElement>) => {
      e.stopPropagation();
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", rotulo);
      const bloco = e.currentTarget.closest(a.tipo === "passo" ? ".bloco-passo" : a.tipo === "secao" ? ".bloco-secao" : "li");
      if (bloco) e.dataTransfer.setDragImage(bloco, 16, 16);
      setArrasto(a);
    },
    onDragEnd: fimArrasto,
  });
  const classeArrasto = (a: Arrasto) => {
    const origem = arrasto !== null && arrasto.tipo === a.tipo && arrasto.passo === a.passo
      && (a.tipo === "passo" || (arrasto.tipo === "secao" && arrasto.secao === a.secao));
    return `${origem ? " arrastando" : ""}${ehAlvo(a) && aceita(a) ? " alvo-arrasto" : ""}`;
  };

  const buscarOpcoes = (campo: Campo, valores: Record<string, string>) =>
    api.opcoesPrevia(processo.codigo, campo, valores);

  const camposPrevia = passos[passoPrevia]?.secoes ?? [];
  // valores padrão como o usuário veria (o sistema troca $solicitante e $hoje de verdade)
  const sistema: Record<string, string> = {
    "$solicitante.login": "(login de quem pedir)",
    "$solicitante.nome": "(nome de quem pedir)",
    "$hoje": new Date().toISOString().slice(0, 10),
  };
  const padroes: Respostas = Object.fromEntries(
    todosCampos(processo)
      .filter((c) => c.padrao !== null && c.padrao !== undefined && c.padrao !== "")
      .map((c) => [c.id, typeof c.padrao === "string" ? (sistema[c.padrao] ?? c.padrao) : c.padrao]),
  );
  // regras de valor automático que dependem de respostas que já vêm marcadas
  const respostasVisao: Respostas = aplicarValores(todosCampos(processo), { ...padroes, ...respostasPrevia }, Object.keys(padroes));

  return (
    <div className="flex flex-col gap-4">
    <div>
      <Segmentado<"montar" | "previa"> rotulo="Modo do formulário" valor={modo} aoMudar={setModo}
        opcoes={[
          { valor: "montar", rotulo: <span className="inline-flex items-center gap-1.5"><PencilRuler className="size-4" /> Montar</span> },
          { valor: "previa", rotulo: <span className="inline-flex items-center gap-1.5"><Eye className="size-4" /> Pré-visualização</span> },
        ]} />
    </div>
    {modo === "montar" ? (
    <div className="editor-form">
      {/* ---------- estrutura ---------- */}
      <section className="cartao coluna-estrutura" aria-label="Estrutura do formulário">
        <h2>Estrutura</h2>
        {passos.map((passo, pi) => (
          <motion.div key={k.passos[pi]} layout="position" transition={MOLA} className={`bloco-passo${classeArrasto({ tipo: "passo", passo: pi })}`} {...recebe({ tipo: "passo", passo: pi })}>
            <div className="linha-titulo">
              {passos.length > 1 && (
                <span className="alca-arrasto" {...alca({ tipo: "passo", passo: pi }, `Arrastar aba ${pi + 1}`)}>
                  <GripVertical className="size-4" />
                </span>
              )}
              <span className="rotulo-aba">Aba {pi + 1}</span>
              <input className="titulo-aba-input" aria-label={`Título da aba ${pi + 1}`} placeholder="Título da aba (ex.: Dados do pedido)" value={passo.titulo}
                onChange={(e) => alterar((p) => { p.formulario.passos[pi].titulo = e.target.value; })} />
              {passos.length > 1 && (
                <button type="button" className="inline-flex size-9 shrink-0 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive" title="Remover aba" aria-label={`Remover aba ${pi + 1}`}
                  onClick={() => { k.passos.splice(pi, 1); k.secoes.splice(pi, 1); alterar((p) => p.formulario.passos.splice(pi, 1)); setSel(null); setPassoPrevia(0); }}>
                  <Trash2 className="size-4" />
                </button>
              )}
            </div>
            {passo.secoes.map((secao, si) => (
              <motion.div key={k.secoes[pi][si]} layout="position" transition={MOLA} className={`bloco-secao${classeArrasto({ tipo: "secao", passo: pi, secao: si })}`}
                {...recebe({ tipo: "secao", passo: pi, secao: si })}>
                <div className="linha-titulo">
                  {passo.secoes.length > 1 && (
                    <span className="alca-arrasto" {...alca({ tipo: "secao", passo: pi, secao: si }, `Arrastar bloco ${si + 1} da aba ${pi + 1}`)}>
                      <GripVertical className="size-3.5" />
                    </span>
                  )}
                  <span className="rotulo-bloco" title={`Bloco ${si + 1} da aba ${pi + 1}`}>Bloco {si + 1}</span>
                  <input className="titulo-bloco-input" placeholder="Título do bloco (opcional)" aria-label={`Título do bloco ${si + 1}`}
                    value={secao.titulo ?? ""}
                    onChange={(e) => alterar((p) => { p.formulario.passos[pi].secoes[si].titulo = e.target.value || null; })} />
                  {passo.secoes.length > 1 && (
                    <button type="button" className="inline-flex size-8 shrink-0 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive" title="Remover bloco" aria-label={`Remover bloco ${si + 1} da aba ${pi + 1}`}
                      onClick={() => { k.secoes[pi].splice(si, 1); alterar((p) => p.formulario.passos[pi].secoes.splice(si, 1)); setSel(null); }}>
                      <Trash2 className="size-3.5" />
                    </button>
                  )}
                </div>
                <ul className="lista-campos-editor">
                  {secao.campos.map((c, ci) => {
                    const caminho = { passo: pi, secao: si, campo: ci };
                    const ativo = sel?.passo === pi && sel.secao === si && sel.campo === ci;
                    const origem = arrasto?.tipo === "campo" && arrasto.passo === pi && arrasto.secao === si && arrasto.campo === ci;
                    const linhaAntes = destinoCampo?.passo === pi && destinoCampo.secao === si && destinoCampo.campo === ci;
                    const linhaDepois = destinoCampo?.passo === pi && destinoCampo.secao === si && destinoCampo.campo === ci + 1 && ci === secao.campos.length - 1;
                    return (
                      <motion.li key={c.id} data-campo={c.id} layout="position" transition={{ type: "spring", stiffness: 500, damping: 38 }}
                        className={`relative${ativo ? " ativo" : ""}${idsComProblema.has(c.id) ? " com-problema" : ""}${origem ? " arrastando" : ""}`}
                        style={{ overflow: "visible" }}
                        onDragOver={(e) => {
                          if (arrasto?.tipo !== "campo") return;
                          e.preventDefault();
                          e.stopPropagation();
                          e.dataTransfer.dropEffect = "move";
                          const caixa = e.currentTarget.getBoundingClientRect();
                          const pos = e.clientY < caixa.top + caixa.height / 2 ? ci : ci + 1;
                          if (destinoCampo?.passo !== pi || destinoCampo.secao !== si || destinoCampo.campo !== pos)
                            setDestinoCampo({ passo: pi, secao: si, campo: pos });
                        }}
                        onDrop={(e) => {
                          if (arrasto?.tipo !== "campo") return;
                          e.preventDefault();
                          e.stopPropagation();
                          if (destinoCampo) moverCampo(arrasto, destinoCampo);
                          fimArrasto();
                        }}>
                        {linhaAntes && <span aria-hidden="true" className="pointer-events-none absolute -top-[5px] right-1 left-1 h-0.5 rounded-full bg-primary" />}
                        {linhaDepois && <span aria-hidden="true" className="pointer-events-none absolute right-1 -bottom-[5px] left-1 h-0.5 rounded-full bg-primary" />}
                        <span className="alca-arrasto self-center" {...alca({ tipo: "campo", ...caminho }, `Arrastar ${c.rotulo}`)}>
                          <GripVertical className="size-3.5" />
                        </span>
                        <button type="button" className="item-campo" onClick={() => { setSel(caminho); setPassoPrevia(pi); }}>
                          <span>{c.rotulo}{c.obrigatorio && " *"}</span>
                          <span className="legenda">{ROTULO_TIPO[c.tipo]}{c.mostrarQuando ? " · condicional" : ""}</span>
                        </button>
                        <span className="acoes-item">
                          <button type="button" aria-label={`Remover ${c.rotulo}`} onClick={() => remover(caminho)}><X className="size-3.5" /></button>
                        </span>
                      </motion.li>
                    );
                  })}
                  {secao.campos.length === 0 && destinoCampo?.passo === pi && destinoCampo.secao === si && (
                    <li aria-hidden="true" className="h-10 rounded-lg border-2 border-dashed border-primary/50 bg-primary/5" />
                  )}
                </ul>
                <button type="button" onClick={() => adicionarCampo(pi, si)}
                  className="flex h-9 w-full items-center justify-center gap-1.5 rounded-lg border border-dashed border-border bg-card text-[13px] font-medium text-muted-foreground transition-all hover:border-primary/50 hover:bg-primary/5 hover:text-primary">
                  <Plus className="size-3.5" /> Adicionar componente
                </button>
              </motion.div>
            ))}
            <button type="button" className="inline-flex h-7 items-center gap-1 self-start rounded-md border border-dashed border-border bg-card px-2.5 text-xs font-medium text-muted-foreground transition-all hover:border-primary/50 hover:bg-primary/5 hover:text-primary" onClick={() =>
              alterar((p) => p.formulario.passos[pi].secoes.push({ titulo: null, campos: [] }))}>
              <Plus className="size-3.5" /> Adicionar bloco
            </button>
          </motion.div>
        ))}
        <button type="button" className="flex h-11 w-full items-center justify-center gap-2 rounded-xl border-2 border-dashed border-border text-sm font-semibold text-muted-foreground transition-all hover:border-primary/50 hover:bg-primary/5 hover:text-primary"
          onClick={() => alterar((p) => p.formulario.passos.push({ titulo: "", secoes: [{ titulo: null, campos: [] }] }))}>
          <Plus className="size-4" /> Adicionar aba
        </button>
      </section>

      {/* ---------- propriedades ---------- */}
      <section className="cartao coluna-propriedades" aria-label="Propriedades do campo">
        <h2>Componente</h2>
        {!campoSel ? (
          <p className="legenda">Selecione um componente na estrutura para editar.</p>
        ) : (
          <PropriedadesCampo campo={campoSel} processo={processo} catalogo={catalogo} aoMudar={mudarCampo} />
        )}
      </section>
    </div>
    ) : (
      /* ---------- pré-visualização ---------- */
      <section className="cartao coluna-previa mx-auto w-full max-w-4xl" aria-label="Pré-visualização">
        <div className="cabecalho-cartao">
          <h2>Pré-visualização</h2>
          <span className="legenda">como o usuário verá</span>
        </div>
        <div className="abas-previa" role="tablist">
          {passos.map((p, i) => (
            <button key={i} type="button" role="tab" aria-selected={i === passoPrevia}
              className={i === passoPrevia ? "ativa" : ""} onClick={() => setPassoPrevia(i)}>
              {i + 1}. {p.titulo || `Aba ${i + 1}`}
            </button>
          ))}
        </div>
        {camposPrevia.map((secao, si) => {
          const visiveis = secao.campos.filter((c) => visivel(c, respostasVisao));
          if (!visiveis.length) return null;
          return (
            <div key={si} className="secao-previa">
              {secao.titulo && <h3 className="titulo-secao">{secao.titulo}</h3>}
              <div className="grade-form">
                {visiveis.map((c) => (
                  <CampoFormulario key={c.id} codigo={processo.codigo} campo={c} respostas={respostasVisao}
                    buscarOpcoes={buscarOpcoes} buscarConsulta={(campo, v) => api.consultaPrevia(processo.codigo, campo, v)}
                    aoMudar={(id, valor, extras) => setRespostasPrevia((r) => {
                      const novo = { ...padroes, ...r, [id]: valor };
                      const mudaram = [id];
                      if (c.lista && extras) for (const [col, dest] of Object.entries(c.lista.preenche)) { novo[dest] = extras[col] ?? ""; mudaram.push(dest); }
                      return aplicarValores(todosCampos(processo), novo, mudaram);
                    })} />
                ))}
              </div>
            </div>
          );
        })}
        {camposPrevia.every((s) => s.campos.length === 0) && <div className="vazio">Esta aba ainda não tem campos.</div>}
      </section>
    )}
    </div>
  );
}

function PropriedadesCampo({ campo, processo, catalogo, aoMudar }: {
  campo: Campo;
  processo: Processo;
  catalogo: ProcedureCatalogo[];
  aoMudar: (m: Partial<Campo>) => void;
}) {
  const outros = todosCampos(processo).filter((c) => c.id !== campo.id && c.tipo !== "informativo");
  const procsLista = catalogo.filter((p) => p.tipo === "lista");
  const proc = catalogo.find((p) => p.nome === campo.lista?.procedure);

  return (
    <div className="propriedades">
      <label className="campo">
        Nome do componente
        <input value={campo.rotulo} onChange={(e) => aoMudar({ rotulo: e.target.value })} />
      </label>
      <div className="linha-dupla">
        <label className="campo">
          Tipo
          <select value={campo.tipo} onChange={(e) => {
            const tipo = e.target.value as TipoCampo;
            const base = novoCampo(tipo, new Set());
            aoMudar({ tipo, opcoes: campo.opcoes.length ? campo.opcoes : base.opcoes, lista: campo.lista ?? base.lista,
              colunas: campo.colunas.length ? campo.colunas : base.colunas, texto: campo.texto ?? base.texto,
              // tabela e texto informativo ocupam a linha inteira (se ainda estava no tamanho padrão)
              largura: base.largura === 3 && campo.largura === 1 ? 3 : campo.largura });
          }}>
            {TIPOS.map((t) => <option key={t.tipo} value={t.tipo}>{t.rotulo}</option>)}
          </select>
        </label>
        <label className="campo">
          Largura
          <select value={campo.largura} onChange={(e) => aoMudar({ largura: Number(e.target.value) })}>
            <option value={1}>1/3</option><option value={4}>1/2</option><option value={2}>2/3</option><option value={3}>Inteira</option>
          </select>
        </label>
      </div>
      {campo.tipo === "consulta" ? (
        <label className="campo">
          <span>Ajuda <span className="legenda">(opcional)</span></span>
          <input value={campo.ajuda ?? ""} onChange={(e) => aoMudar({ ajuda: e.target.value || null })} />
        </label>
      ) : campo.tipo === "informativo" ? (
        <label className="campo">
          Texto
          <textarea rows={4} value={campo.texto ?? ""} onChange={(e) => aoMudar({ texto: e.target.value })} />
        </label>
      ) : (
        <>
          <label className="campo">
            <span>Ajuda <span className="legenda">(opcional)</span></span>
            <input value={campo.ajuda ?? ""} onChange={(e) => aoMudar({ ajuda: e.target.value || null })} />
          </label>
          <div className="opcoes opcoes-linha">
            <label className="opcao">
              <input type="checkbox" checked={campo.obrigatorio} onChange={(e) => aoMudar({ obrigatorio: e.target.checked })} />
              Obrigatório
            </label>
            <label className="opcao">
              <input type="checkbox" checked={campo.somenteLeitura} onChange={(e) => aoMudar({ somenteLeitura: e.target.checked })} />
              Somente leitura
            </label>
          </div>
        </>
      )}

      {(campo.tipo === "escolha_unica" || campo.tipo === "escolha_multipla") && (
        <label className="campo">
          <span>Opções <span className="legenda">(uma por linha)</span></span>
          <textarea rows={4} value={campo.opcoes.map((o) => o.rotulo).join("\n")}
            onChange={(e) => aoMudar({
              opcoes: e.target.value.split("\n").map((linha) => {
                const existente = campo.opcoes.find((o) => o.rotulo === linha);
                return existente ?? { valor: slug(linha, "opcao"), rotulo: linha };
              }),
            })} />
        </label>
      )}

      {campo.tipo === "escolha_unica" && (
        <label className="campo">
          <span>Já vem marcada <span className="legenda">(opcional)</span></span>
          <select value={typeof campo.padrao === "string" ? campo.padrao : ""}
            onChange={(e) => aoMudar({ padrao: e.target.value || null })}>
            <option value="">Nenhuma</option>
            {campo.opcoes.filter((o) => o.rotulo.trim()).map((o) => <option key={o.valor} value={o.valor}>{o.rotulo}</option>)}
          </select>
        </label>
      )}

      {campo.tipo === "escolha_multipla" && (
        <div className="campo">
          <span>Já vêm marcadas <span className="legenda">(opcional)</span></span>
          <div className="opcoes opcoes-linha">
            {campo.opcoes.filter((o) => o.rotulo.trim()).map((o) => {
              const marcadas = Array.isArray(campo.padrao) ? (campo.padrao as string[]) : [];
              return (
                <label key={o.valor} className="opcao">
                  <input type="checkbox" checked={marcadas.includes(o.valor)} onChange={(e) => {
                    const novas = e.target.checked ? [...marcadas, o.valor] : marcadas.filter((v) => v !== o.valor);
                    aoMudar({ padrao: novas.length ? novas : null });
                  }} />
                  {o.rotulo}
                </label>
              );
            })}
          </div>
        </div>
      )}

      {campo.tipo === "consulta" && campo.lista && (
        <ConfigConsulta campo={campo} outros={outros} catalogo={catalogo} aoMudar={aoMudar} />
      )}

      {campo.tipo === "lista" && campo.lista && (
        <fieldset className="grupo-campos">
          <legend>Lista de procedure</legend>
          <label className="campo">
            Procedure
            <select value={campo.lista.procedure} onChange={(e) => {
              const p = catalogo.find((x) => x.nome === e.target.value);
              aoMudar({ lista: { procedure: e.target.value, preenche: campo.lista!.preenche,
                parametros: p ? ligarParametros(p.parametros, outros) : {} } });
            }}>
              <option value="">Escolha…</option>
              {procsLista.map((p) => <option key={p.nome} value={p.nome}>{p.nome}</option>)}
            </select>
          </label>
          {proc && <p className="legenda" style={{ margin: 0 }}>{proc.descricao}</p>}
          {proc && (
            <LigacaoParametros parametros={proc.parametros} ligados={campo.lista.parametros}
              opcoes={outros.map((c) => ({ valor: c.id, rotulo: c.rotulo }))}
              aoMudar={(l) => aoMudar({ lista: { ...campo.lista!, parametros: l } })} />
          )}
          <div className="parametros">
            <span className="legenda">Preenchimento automático (coluna da procedure → campo):</span>
            {Object.entries(campo.lista.preenche).map(([coluna, destino]) => (
              <div key={coluna} className="linha-parametro">
                <code>{coluna}</code>
                <select value={destino} onChange={(e) => aoMudar({ lista: { ...campo.lista!, preenche: { ...campo.lista!.preenche, [coluna]: e.target.value } } })}>
                  {outros.map((c) => <option key={c.id} value={c.id}>{c.rotulo}</option>)}
                </select>
                <button type="button" className="botao-link" aria-label={`Remover ${coluna}`} onClick={() => {
                  const { [coluna]: _x, ...resto } = campo.lista!.preenche;
                  aoMudar({ lista: { ...campo.lista!, preenche: resto } });
                }}>✕</button>
              </div>
            ))}
            <AdicionarPreenche campos={outros.map((c) => ({ valor: c.id, rotulo: c.rotulo }))}
              aoAdicionar={(col, dest) => aoMudar({ lista: { ...campo.lista!, preenche: { ...campo.lista!.preenche, [col]: dest } } })} />
          </div>
        </fieldset>
      )}

      {campo.tipo === "tabela" && (
        <fieldset className="grupo-campos">
          <legend>Colunas</legend>
          {campo.colunas.map((col, i) => (
            <div key={i} className="linha-coluna">
              <input aria-label={`Nome da coluna ${i + 1}`} value={col.rotulo}
                onChange={(e) => aoMudar({ colunas: campo.colunas.map((c, j) => j === i ? { ...c, rotulo: e.target.value, id: slug(e.target.value, "coluna") } : c) })} />
              <select aria-label={`Tipo da coluna ${i + 1}`} value={col.tipo === "lista" ? `lista:${col.lista?.procedure ?? ""}` : col.tipo}
                onChange={(e) => {
                  const v = e.target.value;
                  aoMudar({ colunas: campo.colunas.map((c, j) => j !== i ? c : v.startsWith("lista:")
                    ? { ...c, tipo: "lista", lista: { procedure: v.slice(6), parametros: {}, preenche: {} } }
                    : { ...c, tipo: v as TipoCampo, lista: null }) });
                }}>
                <option value="texto">Texto</option>
                <option value="numero">Número</option>
                {procsLista.filter((p) => p.parametros.length === 0).map((p) => (
                  <option key={p.nome} value={`lista:${p.nome}`}>Lista: {p.nome}</option>
                ))}
              </select>
              <label className="opcao">
                <input type="checkbox" checked={col.obrigatorio}
                  onChange={(e) => aoMudar({ colunas: campo.colunas.map((c, j) => j === i ? { ...c, obrigatorio: e.target.checked } : c) })} />
                Obrig.
              </label>
              <button type="button" className="botao-link" aria-label={`Remover coluna ${i + 1}`}
                onClick={() => aoMudar({ colunas: campo.colunas.filter((_, j) => j !== i) })}>✕</button>
            </div>
          ))}
          <button type="button" className="botao-link" onClick={() =>
            aoMudar({ colunas: [...campo.colunas, novoCampoSimples(`Coluna ${campo.colunas.length + 1}`)] })}>
            + Coluna
          </button>
        </fieldset>
      )}

      <h3 className="mt-1 text-sm font-semibold text-foreground">Condições</h3>
      <EditorCondicoes valor={campo.mostrarQuando} outros={outros} aoMudar={(c) => aoMudar({ mostrarQuando: c })} />
      {TIPOS_COM_VALOR.has(campo.tipo) && (
        <EditorValores campo={campo} outros={outros} aoMudar={(v) => aoMudar({ valoresPorCondicao: v })} />
      )}
    </div>
  );
}

/** Consulta: procedure, o que ela recebe (campos) e o que devolve (preenche campos). */
function ConfigConsulta({ campo, outros, catalogo, aoMudar }: {
  campo: Campo;
  outros: Campo[];
  catalogo: ProcedureCatalogo[];
  aoMudar: (m: Partial<Campo>) => void;
}) {
  const fonte = campo.lista!;
  const procs = catalogo.filter((p) => p.tipo === "consulta");
  const proc = catalogo.find((p) => p.nome === fonte.procedure);
  const opcoes = outros.filter((c) => c.tipo !== "tabela" && c.tipo !== "consulta");
  const escolher = (nome: string) => {
    const p = catalogo.find((x) => x.nome === nome);
    // liga sozinho: parâmetros ao campo de nome mais parecido; o que ela devolve só ao campo
    // de nome igual (o resto a TI escolhe), para não preencher o campo errado
    const igual = (a: string) => a.toLowerCase().replace(/[^a-z0-9]/g, "");
    const preenche = Object.fromEntries((p?.colunas ?? []).flatMap((col) => {
      const alvo = opcoes.find((c) => igual(c.id) === igual(col));
      return alvo ? [[col, alvo.id]] : [];
    }));
    aoMudar({ lista: { procedure: nome, parametros: p ? ligarParametros(p.parametros, opcoes) : {}, preenche } });
  };
  return (
    <section className="flex flex-col gap-3 rounded-xl border border-border bg-muted/30 p-4">
      <h3 className="text-base font-semibold">Consulta</h3>
      <label className="campo">
        Procedure
        <select value={fonte.procedure} onChange={(e) => escolher(e.target.value)}>
          <option value="">Escolha…</option>
          {procs.map((p) => <option key={p.nome} value={p.nome}>{p.nome}</option>)}
        </select>
      </label>
      {proc && <p className="legenda" style={{ margin: 0 }}>{proc.descricao}</p>}
      {proc && (
        <>
          <LigacaoParametros semTitulo parametros={proc.parametros} ligados={fonte.parametros}
            opcoes={opcoes.map((c) => ({ valor: c.id, rotulo: c.rotulo }))}
            aoMudar={(l) => aoMudar({ lista: { ...fonte, parametros: l } })} />
          <span className="pt-1 text-sm font-medium">Preenche</span>
          <div className="flex flex-col gap-2">
            {(proc.colunas ?? []).map((col) => (
              <div key={col} className="grid grid-cols-[minmax(84px,auto)_1fr] items-center gap-2">
                <code className="truncate rounded-md bg-muted px-2 py-1 text-[11px] text-muted-foreground">{col}</code>
                <select aria-label={`Campo que recebe ${col}`} value={fonte.preenche[col] ?? ""}
                  onChange={(e) => {
                    const { [col]: _x, ...resto } = fonte.preenche;
                    aoMudar({ lista: { ...fonte, preenche: e.target.value ? { ...resto, [col]: e.target.value } : resto } });
                  }}>
                  <option value="">não usar</option>
                  {opcoes.map((c) => <option key={c.id} value={c.id}>{c.rotulo}</option>)}
                </select>
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

/** Troca o id de um campo em todo o processo (condições, procedures, regras, exportação). */
function renomearCampo(p: Processo, de: string, para: string): Processo {
  // só onde um campo é citado: o id do próprio campo, condições ("campo"), parâmetros e
  // preenchimentos de procedures, responsável por loja e a exportação. Nunca outras chaves
  // ou textos iguais (um campo "nome" não pode mexer no nome do processo).
  const c = structuredClone(p);
  const trocarValores = (m: Record<string, string> | undefined) => {
    if (m) for (const k of Object.keys(m)) if (m[k] === de) m[k] = para;
  };
  const trocarChave = (m: Record<string, unknown> | undefined) => {
    if (m && de in m) {
      m[para] = m[de];
      delete m[de];
    }
  };
  const visitar = (x: unknown): void => {
    if (Array.isArray(x)) return x.forEach(visitar);
    if (!x || typeof x !== "object") return;
    const o = x as Record<string, unknown>;
    for (const [k, v] of Object.entries(o)) {
      if ((k === "campo" || k === "campoLoja") && v === de) o[k] = para;
      else if ((k === "parametros" || k === "preenche") && v && typeof v === "object" && !Array.isArray(v))
        trocarValores(v as Record<string, string>);
      else visitar(v);
    }
  };
  for (const passo of c.formulario.passos)
    for (const secao of passo.secoes)
      for (const campo of secao.campos) {
        if (campo.id === de) campo.id = para;
        visitar(campo.mostrarQuando);
        visitar(campo.lista);
        campo.colunas.forEach((col) => { visitar(col.mostrarQuando); visitar(col.lista); });
      }
  c.etapas.forEach(visitar);
  c.raias.forEach((r) => visitar(r.responsavel));
  trocarChave(c.exportacao.formulario.colunas);
  trocarChave(c.exportacao.transacao.colunas);
  trocarChave(c.exportacao.itens);
  return c;
}

function AdicionarPreenche({ campos, aoAdicionar }: {
  campos: { valor: string; rotulo: string }[];
  aoAdicionar: (coluna: string, destino: string) => void;
}) {
  const [coluna, setColuna] = useState("");
  const [destino, setDestino] = useState("");
  return (
    <div className="linha-parametro">
      <input aria-label="Coluna da procedure" placeholder="coluna" value={coluna} onChange={(e) => setColuna(e.target.value)} />
      <select aria-label="Campo que recebe" value={destino} onChange={(e) => setDestino(e.target.value)}>
        <option value="">campo…</option>
        {campos.map((c) => <option key={c.valor} value={c.valor}>{c.rotulo}</option>)}
      </select>
      <button type="button" className="botao-link" disabled={!coluna || !destino}
        onClick={() => { aoAdicionar(coluna.trim(), destino); setColuna(""); setDestino(""); }}>
        Adicionar
      </button>
    </div>
  );
}

// ---------------- condições para o componente aparecer ----------------

type Simples = { campo: string; op: string; valor?: unknown };
const OPERACOES = [
  { op: "=", rotulo: "=" },
  { op: "!=", rotulo: "≠" },
  { op: "preenchido", rotulo: "preenchido" },
  { op: "vazio", rotulo: "não preenchido" },
];
const SEM_VALOR = new Set(["preenchido", "vazio"]);

/** Lê a condição gravada como uma lista simples ligada por E ou OU (null = formato que a tela não monta). */
function lerCondicoes(c: Condicao | null): { ligacao: "e" | "ou"; itens: Simples[] } | null {
  if (!c) return { ligacao: "e", itens: [] };
  if ("campo" in c) return { ligacao: "e", itens: [c] };
  const ligacao = "e" in c ? "e" : "ou" in c ? "ou" : null;
  if (!ligacao) return null;
  const lista = "e" in c ? c.e : "ou" in c ? c.ou : [];
  return lista.every((x) => "campo" in x) ? { ligacao, itens: lista as Simples[] } : null;
}

function montarCondicao(ligacao: "e" | "ou", itens: Simples[]): Condicao | null {
  if (itens.length === 0) return null;
  if (itens.length === 1) return itens[0];
  return ligacao === "e" ? { e: itens } : { ou: itens };
}

function EditorCondicoes({ valor, outros, aoMudar }: {
  valor: Condicao | null;
  outros: Campo[];
  aoMudar: (c: Condicao | null) => void;
}) {
  const lida = lerCondicoes(valor);
  if (!lida) {
    return (
      <fieldset className="grupo-campos">
        <legend>Mostrar só quando</legend>
        <p className="legenda">Condição composta, montada fora desta tela. Mantida como está.</p>
      </fieldset>
    );
  }
  const { ligacao, itens } = lida;
  const nova = (): Simples => ({ campo: outros[0]?.id ?? "", op: "=", valor: "" });
  const salvar = (l: "e" | "ou", lista: Simples[]) => aoMudar(montarCondicao(l, lista));
  const mudarItem = (i: number, m: Partial<Simples>) => salvar(ligacao, itens.map((x, j) => (j === i ? { ...x, ...m } : x)));

  return (
    <fieldset className="grupo-campos">
      <legend>Mostrar só quando</legend>
      <label className="opcao">
        <input type="checkbox" checked={itens.length > 0} onChange={(e) => salvar(ligacao, e.target.checked ? [nova()] : [])} />
        Este componente depende de outra resposta
      </label>
      {itens.map((cond, i) => {
        const campoCond = outros.find((c) => c.id === cond.campo);
        return (
          <div key={i} className="flex flex-col gap-2">
            {i > 0 && (
              <div className="flex items-center gap-2">
                <span className="h-px flex-1 bg-border" />
                <Segmentado<"e" | "ou"> rotulo="Como juntar as condições" valor={ligacao} aoMudar={(l) => salvar(l, itens)}
                  opcoes={[{ valor: "e", rotulo: "E" }, { valor: "ou", rotulo: "OU" }]} />
                <span className="h-px flex-1 bg-border" />
              </div>
            )}
            <div className="linha-condicao flex items-center gap-1.5">
              <select aria-label={`Campo da condição ${i + 1}`} className="min-w-0 flex-1" value={cond.campo}
                onChange={(e) => mudarItem(i, { campo: e.target.value, valor: "" })}>
                {outros.map((c) => <option key={c.id} value={c.id}>{c.rotulo}</option>)}
              </select>
              <select aria-label={`Operação da condição ${i + 1}`} className="w-auto shrink-0" value={cond.op}
                onChange={(e) => mudarItem(i, SEM_VALOR.has(e.target.value) ? { op: e.target.value, valor: undefined } : { op: e.target.value })}>
                {OPERACOES.map((o) => <option key={o.op} value={o.op}>{o.rotulo}</option>)}
              </select>
              {!SEM_VALOR.has(cond.op) && (campoCond?.opcoes.length ? (
                <select aria-label={`Valor da condição ${i + 1}`} className="min-w-0 flex-1" value={String(cond.valor ?? "")}
                  onChange={(e) => mudarItem(i, { valor: e.target.value })}>
                  <option value="">—</option>
                  {campoCond.opcoes.map((o) => <option key={o.valor} value={o.valor}>{o.rotulo}</option>)}
                </select>
              ) : (
                <input aria-label={`Valor da condição ${i + 1}`} className="min-w-0 flex-1" value={String(cond.valor ?? "")}
                  onChange={(e) => mudarItem(i, { valor: e.target.value })} />
              ))}
              <button type="button" aria-label={`Remover condição ${i + 1}`} title="Remover condição"
                onClick={() => salvar(ligacao, itens.filter((_, j) => j !== i))}
                className="flex size-8 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive">
                <X className="size-4" />
              </button>
            </div>
          </div>
        );
      })}
      {itens.length > 0 && (
        <button type="button" onClick={() => salvar(ligacao, [...itens, nova()])}
          className="inline-flex h-8 items-center gap-1.5 self-start rounded-md border border-dashed border-border bg-card px-2.5 text-xs font-medium text-muted-foreground transition-all hover:border-primary/50 hover:bg-primary/5 hover:text-primary">
          <Plus className="size-3.5" /> Adicionar condição
        </button>
      )}
    </fieldset>
  );
}

// ---------------- valor que depende de outra resposta ----------------

const TIPOS_COM_VALOR = new Set<TipoCampo>(["texto", "texto_longo", "numero", "data", "escolha_unica"]);
type Regra = { se: Condicao; valor: unknown };

/** Ex.: Cor = verde → 120 reais; Cor = azul → 100 reais. Vale a primeira regra que bater. */
function EditorValores({ campo, outros, aoMudar }: {
  campo: Campo;
  outros: Campo[];
  aoMudar: (v: Regra[]) => void;
}) {
  const regras = campo.valoresPorCondicao ?? [];
  const nova = (): Regra => ({ se: { campo: outros[0]?.id ?? "", op: "=", valor: "" }, valor: "" });
  const mudar = (i: number, r: Regra) => aoMudar(regras.map((x, j) => (j === i ? r : x)));

  return (
    <fieldset className="grupo-campos">
      <legend>Valor automático</legend>
      <label className="opcao">
        <input type="checkbox" checked={regras.length > 0} onChange={(e) => aoMudar(e.target.checked ? [nova()] : [])} />
        O valor depende de outra resposta
      </label>
      {regras.map((regra, i) => {
        if (!("campo" in regra.se)) {
          return <p key={i} className="legenda">Regra {i + 1}: condição composta, montada fora desta tela. Mantida como está.</p>;
        }
        const cond = regra.se;
        const campoCond = outros.find((c) => c.id === cond.campo);
        return (
          <div key={i} className="flex flex-col gap-1.5 rounded-lg border border-border bg-muted/40 p-2">
            <div className="flex items-center gap-1.5">
              <span className="w-6 shrink-0 text-xs font-medium text-muted-foreground">Se</span>
              <select aria-label={`Campo da regra ${i + 1}`} className="min-w-0 flex-1" value={cond.campo}
                onChange={(e) => mudar(i, { ...regra, se: { campo: e.target.value, op: cond.op, valor: SEM_VALOR.has(cond.op) ? undefined : "" } })}>
                {outros.map((c) => <option key={c.id} value={c.id}>{c.rotulo}</option>)}
              </select>
              <select aria-label={`Operação da regra ${i + 1}`} className="w-auto shrink-0" value={cond.op}
                onChange={(e) => mudar(i, { ...regra, se: SEM_VALOR.has(e.target.value) ? { campo: cond.campo, op: e.target.value } : { ...cond, op: e.target.value } })}>
                {OPERACOES.map((o) => <option key={o.op} value={o.op}>{o.rotulo}</option>)}
              </select>
              {!SEM_VALOR.has(cond.op) && (campoCond?.opcoes.length ? (
                <select aria-label={`Valor da regra ${i + 1}`} className="min-w-0 flex-1" value={String(cond.valor ?? "")}
                  onChange={(e) => mudar(i, { ...regra, se: { ...cond, valor: e.target.value } })}>
                  <option value="">—</option>
                  {campoCond.opcoes.map((o) => <option key={o.valor} value={o.valor}>{o.rotulo}</option>)}
                </select>
              ) : (
                <input aria-label={`Valor da regra ${i + 1}`} className="min-w-0 flex-1" value={String(cond.valor ?? "")}
                  onChange={(e) => mudar(i, { ...regra, se: { ...cond, valor: e.target.value } })} />
              ))}
              <button type="button" aria-label={`Remover regra ${i + 1}`} title="Remover regra"
                onClick={() => aoMudar(regras.filter((_, j) => j !== i))}
                className="flex size-8 shrink-0 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive">
                <X className="size-4" />
              </button>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-6 shrink-0 text-xs font-medium text-muted-foreground">=</span>
              {campo.tipo === "escolha_unica" ? (
                <select aria-label={`Valor do componente na regra ${i + 1}`} className="min-w-0 flex-1" value={String(regra.valor ?? "")}
                  onChange={(e) => mudar(i, { ...regra, valor: e.target.value })}>
                  <option value="">—</option>
                  {campo.opcoes.map((o) => <option key={o.valor} value={o.valor}>{o.rotulo}</option>)}
                </select>
              ) : (
                <input aria-label={`Valor do componente na regra ${i + 1}`} className="min-w-0 flex-1"
                  type={campo.tipo === "numero" ? "number" : campo.tipo === "data" ? "date" : "text"}
                  value={String(regra.valor ?? "")}
                  onChange={(e) => mudar(i, { ...regra, valor: campo.tipo === "numero" && e.target.value !== "" ? Number(e.target.value) : e.target.value })} />
              )}
              <span className="w-8 shrink-0" />
            </div>
          </div>
        );
      })}
      {regras.length > 0 && (
        <>
          <button type="button" onClick={() => aoMudar([...regras, nova()])}
            className="inline-flex h-8 items-center gap-1.5 self-start rounded-md border border-dashed border-border bg-card px-2.5 text-xs font-medium text-muted-foreground transition-all hover:border-primary/50 hover:bg-primary/5 hover:text-primary">
            <Plus className="size-3.5" /> Adicionar regra
          </button>
          <p className="legenda">Vale a primeira regra que bater; se nenhuma bater, o componente fica vazio.
            {campo.tipo === "escolha_unica" && " Com uma regra atendida, só a opção dela aparece."}
            {!campo.somenteLeitura && " Marque “Somente leitura” para a pessoa não trocar o valor."}</p>
        </>
      )}
    </fieldset>
  );
}
