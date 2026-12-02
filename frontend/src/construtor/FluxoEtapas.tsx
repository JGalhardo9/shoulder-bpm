import { useMemo, useState } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Connection,
  type Edge,
  type EdgeChangeset,
  type Node,
  type NodeChangeset,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { Etapa, ProcedureCatalogo, Processo, TipoEtapa } from "../api";
import PainelEtapa from "./PainelEtapa";
import { ROTULO_ETAPA, idUnico, slug } from "./util";

type DadosNo = { etapa: Etapa; comProblema: boolean };

function resumo(e: Etapa) {
  if (e.tipo === "aprovacao" || e.tipo === "tarefa") {
    const quem = e.responsavel?.descricao || "Sem responsável";
    return e.prazoDiasUteis !== null ? `${quem} · ${e.prazoDiasUteis} dia(s) útil(eis)` : quem;
  }
  if (e.tipo === "automacao") return e.procedure ?? "Sem procedure";
  if (e.tipo === "regra") return e.se && "campo" in e.se ? `${e.se.campo} ${e.se.op} ${String(e.se.valor ?? "")}` : "Sem condição";
  return null;
}

function NoEtapa({ data, selected }: NodeProps<Node<DadosNo>>) {
  const { etapa, comProblema } = data;
  const sub = resumo(etapa);
  return (
    <div className={`no-etapa no-${etapa.tipo}${selected ? " selecionado" : ""}${comProblema ? " com-problema" : ""}`}>
      {etapa.tipo !== "inicio" && <Handle type="target" position={Position.Top} />}
      <span className="no-tipo">{ROTULO_ETAPA[etapa.tipo]}</span>
      <strong>{etapa.titulo}</strong>
      {sub && <span className="no-sub">{sub}</span>}
      {etapa.tipo === "regra" ? (
        <>
          <Handle type="source" id="sim" position={Position.Bottom} />
          <Handle type="source" id="nao" position={Position.Right} />
        </>
      ) : (
        etapa.tipo !== "fim" && <Handle type="source" position={Position.Bottom} />
      )}
    </div>
  );
}

const TIPOS_NO = { etapa: NoEtapa };

const NOVAS: { tipo: TipoEtapa; titulo: string }[] = [
  { tipo: "aprovacao", titulo: "Aprovação" },
  { tipo: "tarefa", titulo: "Tarefa" },
  { tipo: "automacao", titulo: "Automação" },
  { tipo: "regra", titulo: "Regra" },
  { tipo: "fim", titulo: "Fim" },
];

interface Props {
  processo: Processo;
  catalogo: ProcedureCatalogo[];
  idsComProblema: Set<string>;
  aoMudar: (p: Processo) => void;
}

export default function FluxoEtapas({ processo, catalogo, idsComProblema, aoMudar }: Props) {
  const [selecionada, setSelecionada] = useState<string | null>(null);

  const nos: Node<DadosNo>[] = useMemo(
    () =>
      processo.etapas.map((e, i) => ({
        id: e.id,
        type: "etapa",
        position: e.posicao ?? { x: 0, y: i * 140 },
        data: { etapa: e, comProblema: idsComProblema.has(e.id) },
        selected: e.id === selecionada,
        deletable: e.tipo !== "inicio",
      })),
    [processo.etapas, idsComProblema, selecionada],
  );

  const setas: Edge[] = useMemo(() => {
    const seta = { type: "smoothstep", markerEnd: { type: MarkerType.ArrowClosed } };
    const lista: Edge[] = processo.transicoes.map(([de, para]) => ({
      id: `t:${de}>${para}`, source: de, target: para, ...seta,
    }));
    for (const e of processo.etapas) {
      if (e.tipo !== "regra") continue;
      if (e.entao) lista.push({ id: `sim:${e.id}`, source: e.id, sourceHandle: "sim", target: e.entao, label: "Sim", ...seta });
      if (e.senao) lista.push({ id: `nao:${e.id}`, source: e.id, sourceHandle: "nao", target: e.senao, label: "Não", ...seta });
    }
    return lista;
  }, [processo.transicoes, processo.etapas]);

  const mudarEtapa = (id: string, mudanca: Partial<Etapa>) =>
    aoMudar({ ...processo, etapas: processo.etapas.map((e) => (e.id === id ? { ...e, ...mudanca } : e)) });

  const removerEtapa = (id: string) => {
    if (processo.etapas.find((e) => e.id === id)?.tipo === "inicio") return;
    aoMudar({
      ...processo,
      etapas: processo.etapas
        .filter((e) => e.id !== id)
        .map((e) => ({ ...e, entao: e.entao === id ? null : e.entao, senao: e.senao === id ? null : e.senao })),
      transicoes: processo.transicoes.filter(([de, para]) => de !== id && para !== id),
    });
    if (selecionada === id) setSelecionada(null);
  };

  const aoMudarNos = (mudancas: NodeChangeset<Node<DadosNo>>) => {
    let p = processo;
    for (const m of mudancas.toArray()) {
      if (m.type === "position" && m.position) {
        const pos = m.position;
        p = { ...p, etapas: p.etapas.map((e) => (e.id === m.id ? { ...e, posicao: { x: Math.round(pos.x), y: Math.round(pos.y) } } : e)) };
      } else if (m.type === "select") {
        setSelecionada((atual) => (m.selected ? m.id : atual === m.id ? null : atual));
      } else if (m.type === "remove") {
        removerEtapa(m.id);
        return;
      }
    }
    if (p !== processo) aoMudar(p);
  };

  const aoMudarSetas = (mudancas: EdgeChangeset<Edge>) => {
    const removidas = mudancas.getByType("remove").map((m) => m.id);
    if (!removidas.length) return;
    aoMudar({
      ...processo,
      transicoes: processo.transicoes.filter(([de, para]) => !removidas.includes(`t:${de}>${para}`)),
      etapas: processo.etapas.map((e) => ({
        ...e,
        entao: removidas.includes(`sim:${e.id}`) ? null : e.entao,
        senao: removidas.includes(`nao:${e.id}`) ? null : e.senao,
      })),
    });
  };

  const ligar = (c: Connection) => {
    if (!c.source || !c.target || c.source === c.target) return;
    if (c.sourceHandle === "sim" || c.sourceHandle === "nao") {
      mudarEtapa(c.source, c.sourceHandle === "sim" ? { entao: c.target } : { senao: c.target });
      return;
    }
    // cada etapa tem uma única saída: a nova seta substitui a anterior
    aoMudar({
      ...processo,
      transicoes: [...processo.transicoes.filter(([de]) => de !== c.source), [c.source, c.target]],
    });
  };

  const adicionar = (tipo: TipoEtapa, titulo: string) => {
    const ids = new Set(processo.etapas.map((e) => e.id));
    const id = idUnico(slug(titulo, "etapa"), ids);
    const maisBaixa = Math.max(0, ...processo.etapas.map((e) => e.posicao?.y ?? 0));
    const nova: Etapa = {
      id, tipo, titulo, responsavel: null, procedure: null, parametros: {}, se: null,
      entao: null, senao: null, posicao: { x: 260, y: maisBaixa + 140 },
      prazoDiasUteis: tipo === "aprovacao" || tipo === "tarefa" ? 1 : null,
    };
    aoMudar({ ...processo, etapas: [...processo.etapas, nova] });
    setSelecionada(id);
  };

  const etapaSel = processo.etapas.find((e) => e.id === selecionada) ?? null;

  return (
    <div className="construtor-fluxo">
      <div className="paleta" role="toolbar" aria-label="Adicionar etapa">
        <span className="legenda">Adicionar:</span>
        {NOVAS.map((n) => (
          <button key={n.tipo} type="button" className={`botao-paleta no-${n.tipo}`} onClick={() => adicionar(n.tipo, n.titulo)}>
            + {ROTULO_ETAPA[n.tipo]}
          </button>
        ))}
        <span className="legenda dica-fluxo">
          Arraste da bolinha de baixo de uma etapa até outra para ligar. Selecione e aperte Delete para apagar.
        </span>
      </div>
      <div className="fluxo-e-painel">
        <div className="tela-fluxo">
          <ReactFlow
            nodes={nos}
            edges={setas}
            nodeTypes={TIPOS_NO}
            onNodesChange={aoMudarNos}
            onEdgesChange={aoMudarSetas}
            onConnect={ligar}
            onPaneClick={() => setSelecionada(null)}
            deleteKeyCode={["Delete", "Backspace"]}
            fitView
            fitViewOptions={{ padding: 0.3 }}
            proOptions={{ hideAttribution: true }}
          >
            <Background gap={20} />
            <Controls showInteractive={false} />
          </ReactFlow>
        </div>
        <aside className="painel-lateral" aria-label="Propriedades da etapa">
          {etapaSel ? (
            <PainelEtapa
              key={etapaSel.id}
              etapa={etapaSel}
              processo={processo}
              catalogo={catalogo}
              aoMudar={(m) => mudarEtapa(etapaSel.id, m)}
              aoRemover={() => removerEtapa(etapaSel.id)}
            />
          ) : (
            <p className="legenda">Clique numa etapa para editar o responsável, o prazo, a procedure ou a regra.</p>
          )}
        </aside>
      </div>
    </div>
  );
}
