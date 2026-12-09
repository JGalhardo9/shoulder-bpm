/* Desenho BPMN do processo com o caminho do pedido pintado: feito, etapa atual, erro e o que falta.
   Só para ver: sem arrastar nem rolar, sempre com o fluxo inteiro na tela. */
import Viewer from "bpmn-js/lib/Viewer";
import "bpmn-js/dist/assets/diagram-js.css";
import "bpmn-js/dist/assets/bpmn-js.css";
import "bpmn-js/dist/assets/bpmn-font/css/bpmn-embedded.css";
import { useEffect, useRef } from "react";
import { idEtapa } from "@/construtor/bpmnParaDefinicao";
import { cn } from "@/lib/utils";

type Elemento = {
  id: string;
  type: string;
  source?: Elemento;
  target?: Elemento;
  outgoing?: Elemento[];
};

const ALCANCADO = new Set(["feito", "atual", "erro"]);

const LEGENDA = [
  { rotulo: "Feito", cor: "bg-emerald-100 ring-emerald-500" },
  { rotulo: "Está aqui", cor: "bg-indigo-100 ring-indigo-600" },
  { rotulo: "Erro", cor: "bg-red-100 ring-red-500" },
  { rotulo: "A seguir", cor: "bg-white ring-zinc-300" },
  { rotulo: "Não executada", cor: "bg-zinc-100 ring-zinc-300" },
];

export default function FluxoPedido({ xml, estados, caminho, className }: {
  xml: string;
  estados: Record<string, string>;
  /** Setas que o pedido percorreu (etapa de → etapa para). Sem ele, deduz pelas etapas alcançadas. */
  caminho?: [string, string][] | null;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const v = new Viewer({ container: ref.current! });
    const caber = () => (v.get("canvas") as { zoom: (z: string, c: string) => void }).zoom("fit-viewport", "auto");
    const observador = new ResizeObserver(() => caber());
    v.importXML(xml)
      .then(() => {
        const canvas = v.get("canvas") as {
          zoom: (z: string | number, c?: string) => number;
          addMarker: (id: string, m: string) => void;
        };
        const registro = v.get("elementRegistry") as { getAll: () => Elemento[] };
        const todos = registro.getAll();
        const estado = new Map<string, string>();
        for (const el of todos) {
          const e = estados[idEtapa(el.id)];
          if (e) estado.set(el.id, e);
        }
        // decisões (gateways) contam como feitas quando o pedido seguiu por uma das saídas
        const percorridas = caminho ? new Set(caminho.map(([de, para]) => `${de}>${para}`)) : null;
        let mudou = !percorridas;
        while (mudou) {
          mudou = false;
          for (const el of todos) {
            if (!el.type.endsWith("Gateway") || ALCANCADO.has(estado.get(el.id) ?? "")) continue;
            if ((el.outgoing ?? []).some((s) => s.target && ALCANCADO.has(estado.get(s.target.id) ?? ""))) {
              estado.set(el.id, "feito");
              mudou = true;
            }
          }
        }
        for (const [id, e] of estado) canvas.addMarker(id, `etapa-${e}`);
        // setas por onde o pedido passou
        for (const el of todos) {
          if (el.type !== "bpmn:SequenceFlow" || !el.source || !el.target) continue;
          const passou = percorridas
            ? percorridas.has(`${idEtapa(el.source.id)}>${idEtapa(el.target.id)}`)
            : ALCANCADO.has(estado.get(el.source.id) ?? "") && ALCANCADO.has(estado.get(el.target.id) ?? "");
          if (passou) {
            canvas.addMarker(el.id, "seta-percorrida");
          }
        }
        caber();
        observador.observe(ref.current!);
      })
      .catch(() => undefined);
    return () => {
      observador.disconnect();
      v.destroy();
    };
  }, [xml, estados, caminho]);

  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <div className="overflow-hidden rounded-lg border border-border bg-white">
        <div ref={ref} className="modelador-bpmn fluxo-pedido h-[420px] w-full" />
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {LEGENDA.map((l) => (
          <li key={l.rotulo} className="inline-flex items-center gap-1.5">
            <span className={cn("size-3 rounded-sm ring-2", l.cor)} aria-hidden="true" />
            {l.rotulo}
          </li>
        ))}
      </ul>
    </div>
  );
}
