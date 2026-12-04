/* Converte o desenho BPMN (bpmn-js) nas etapas, setas e raias que o motor executa. */
import type { Etapa, Processo, Raia, TipoEtapa } from "@/api";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Elemento = any;

const NOS = new Set([
  "bpmn:StartEvent", "bpmn:EndEvent", "bpmn:UserTask", "bpmn:Task", "bpmn:ManualTask",
  "bpmn:SendTask", "bpmn:ReceiveTask", "bpmn:ServiceTask", "bpmn:ScriptTask", "bpmn:ExclusiveGateway",
]);
/** Atividades feitas por pessoas (a função da raia). Send e receive task também ficam com a função. */
const HUMANOS = new Set(["bpmn:UserTask", "bpmn:Task", "bpmn:ManualTask", "bpmn:SendTask", "bpmn:ReceiveTask"]);

export const ehNo = (e: Elemento) => NOS.has(e.type);
export const ehHumano = (tipo?: string) => !!tipo && HUMANOS.has(tipo);

/** Id do BPMN -> id de etapa válido (minúsculas, letras, números e _). */
export function idEtapa(idBpmn: string) {
  const s = idBpmn.toLowerCase().replace(/[^a-z0-9_]/g, "_").slice(0, 60);
  return /^[a-z]/.test(s) ? s : `e_${s}`.slice(0, 60);
}

const TITULO_PADRAO: Record<TipoEtapa, string> = {
  inicio: "Início", fim: "Fim", tarefa: "Tarefa", aprovacao: "Aprovação",
  automacao: "Automação", regra: "Decisão", aviso: "Aviso",
};

function tipoEtapa(e: Elemento, anterior?: Etapa): TipoEtapa {
  switch (e.type) {
    case "bpmn:StartEvent": return "inicio";
    case "bpmn:EndEvent": return "fim";
    case "bpmn:ServiceTask":
    case "bpmn:ScriptTask": return "automacao";
    case "bpmn:ExclusiveGateway": return "regra";
    default: return anterior?.tipo === "aprovacao" ? "aprovacao" : "tarefa";
  }
}

export function raiaDoElemento(e: Elemento, raias: Elemento[]): Elemento | undefined {
  return raias.find((l) => (l.businessObject.flowNodeRef ?? []).includes(e.businessObject));
}

export function converter(
  elementos: Elemento[],
  processo: Processo,
  tiposNovos: Record<string, TipoEtapa>,
): Pick<Processo, "etapas" | "transicoes" | "raias"> {
  const anteriores = new Map(processo.etapas.map((e) => [e.id, e]));
  const raiasAnteriores = new Map(processo.raias.map((r) => [r.id, r]));
  const lanes = elementos.filter((e) => e.type === "bpmn:Lane");
  const nos = elementos.filter(ehNo);
  const setas = elementos.filter((e) => e.type === "bpmn:SequenceFlow");

  const raias: Raia[] = lanes.map((l) => ({
    id: l.id,
    nome: l.businessObject.name || "Raia",
    responsavel: raiasAnteriores.get(l.id)?.responsavel ?? null,
  }));
  const raiaPorId = new Map(raias.map((r) => [r.id, r]));

  const etapas: Etapa[] = nos.map((n) => {
    const id = idEtapa(n.id);
    const ant = anteriores.get(id);
    // o tipo escolhido na paleta só vale enquanto a forma continua sendo uma atividade humana
    const tipo = ehHumano(n.type) && tiposNovos[n.id] ? tiposNovos[n.id] : tipoEtapa(n, ant);
    const humana = tipo === "aprovacao" || tipo === "tarefa";
    const lane = raiaDoElemento(n, lanes);
    const raia = lane ? raiaPorId.get(lane.id) : undefined;
    const saidas = setas.filter((s) => s.businessObject.sourceRef?.id === n.id);
    const alvo = (rotulo: string) => {
      const s = saidas.find((x) => (x.businessObject.name ?? "").trim().toLowerCase() === rotulo);
      return s ? idEtapa(s.businessObject.targetRef.id) : null;
    };
    return {
      id,
      tipo,
      titulo: n.businessObject.name || TITULO_PADRAO[tipo],
      responsavel: humana && raia?.responsavel ? { ...raia.responsavel, descricao: raia.nome } : null,
      // tarefa não tem prazo; aprovação tem prazo em dias úteis ou fica sem limite (null) até decidirem
      prazoDiasUteis: tipo === "aprovacao" ? (ant?.tipo === "aprovacao" ? ant.prazoDiasUteis : 2) : null,
      procedure: tipo === "automacao" ? (ant?.procedure ?? null) : null,
      parametros: tipo === "automacao" ? (ant?.parametros ?? {}) : {},
      se: tipo === "regra" ? (ant?.se ?? null) : null,
      entao: tipo === "regra" ? alvo("sim") : null,
      senao: tipo === "regra" ? alvo("não") ?? alvo("nao") : null,
      posicao: null,
    };
  });

  const ids = new Set(etapas.map((e) => e.id));
  const vistos = new Set<string>();
  const transicoes: [string, string][] = [];
  for (const s of setas) {
    const de = s.businessObject.sourceRef;
    const para = s.businessObject.targetRef;
    if (!de || !para || de.$type === "bpmn:ExclusiveGateway") continue;
    const a = idEtapa(de.id);
    const b = idEtapa(para.id);
    if (!ids.has(a) || !ids.has(b) || vistos.has(a)) continue;
    vistos.add(a);
    transicoes.push([a, b]);
  }
  return { etapas, transicoes, raias };
}
