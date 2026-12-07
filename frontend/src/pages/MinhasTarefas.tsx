import { motion } from "motion/react";
import { CalendarClock, ChevronRight, CircleCheckBig } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type TarefaResumo } from "../api";
import { Skeleton } from "@/components/ui/basicos";
import { cn } from "@/lib/utils";
import { prazoTexto, quando } from "./formatos";
import { CabecalhoPagina, SeloProtocolo, SeloSigla, Vazio } from "./visual";

export default function MinhasTarefas() {
  const [tarefas, setTarefas] = useState<TarefaResumo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    const carregar = () =>
      api.minhasTarefas().then(setTarefas).catch(() => setErro("Não foi possível carregar as pendências."));
    carregar();
    window.addEventListener("bpm:tarefas-mudaram", carregar); // chegou tarefa nova pelo sino
    return () => window.removeEventListener("bpm:tarefas-mudaram", carregar);
  }, []);

  const atrasadas = tarefas?.filter((t) => t.atrasada).length ?? 0;

  return (
    <div className="flex flex-col gap-6">
      <CabecalhoPagina
        titulo="Pendências"
        subtitulo={
          tarefas && tarefas.length > 0
            ? `${tarefas.length} tarefa${tarefas.length === 1 ? "" : "s"} com você${atrasadas ? ` · ${atrasadas} atrasada${atrasadas === 1 ? "" : "s"}` : ""}`
            : "As tarefas que estão com você, as atrasadas primeiro."
        }
      />

      {erro && <p className="rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">{erro}</p>}

      {tarefas === null && !erro && (
        <div className="flex flex-col gap-3">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-24 rounded-xl" />)}
        </div>
      )}

      {tarefas && tarefas.length === 0 && (
        <Vazio icone={CircleCheckBig} titulo="Nenhuma pendência com você agora.">
          Quando chegar uma tarefa, ela aparece aqui e no sino de avisos.
        </Vazio>
      )}

      <div className="flex flex-col gap-3">
        {tarefas?.map((t, i) => {
          const prazo = prazoTexto(t.prazo, t.atrasada, t.vence_hoje);
          return (
            <motion.div key={t.id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0, transition: { delay: Math.min(i * 0.03, 0.3) } }}>
              <Link to={`/tarefas/${t.protocolo}`}
                className={cn(
                  "group relative flex items-center gap-4 overflow-hidden rounded-xl border border-border bg-card p-5 pl-6 shadow-xs transition-all duration-200",
                  "hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-[0_12px_28px_-16px_rgba(79,70,229,0.45)]",
                )}>
                <span aria-hidden="true" className={cn("absolute inset-y-0 left-0 w-1",
                  t.atrasada ? "bg-red-500" : t.vence_hoje ? "bg-amber-400" : "bg-primary/30")} />
                <div className="flex min-w-0 flex-1 flex-col gap-1.5">
                  <div className="flex min-w-0 flex-wrap items-center gap-2">
                    <SeloSigla>{t.processo}</SeloSigla>
                    <strong className="truncate text-[15px]">{t.titulo}</strong>
                  </div>
                  <span className="truncate text-sm text-muted-foreground">
                    {t.nome_processo} · aberto por {t.solicitante} em {quando(t.criada_em)}
                  </span>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-2">
                  <SeloProtocolo>{t.protocolo}</SeloProtocolo>
                  <span className={cn("inline-flex items-center gap-1 text-xs font-medium",
                    t.atrasada ? "text-red-600" : t.vence_hoje ? "text-amber-700" : "text-muted-foreground")}>
                    <CalendarClock className="size-3.5" /> {prazo.texto}
                  </span>
                </div>
                <ChevronRight className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5" />
              </Link>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
