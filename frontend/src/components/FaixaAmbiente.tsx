/* Faixa no topo que diz em que ambiente a pessoa está (some em produção). */
import { FlaskConical, Wrench } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type Ambiente } from "@/api";
import { cn } from "@/lib/utils";

/** Altura da faixa: o menu lateral e o topo do celular ficam logo abaixo dela. */
export const ALTURA_FAIXA = 28;

let lido: Promise<Ambiente> | null = null;

/** Ambiente da API (dev, hml ou prod), lido uma vez por carregamento da página. */
export function useAmbiente(): Ambiente | null {
  const [ambiente, setAmbiente] = useState<Ambiente | null>(null);
  useEffect(() => {
    lido ??= api.configLogin().then((c) => c.ambiente ?? "prod").catch(() => "prod" as const);
    let vivo = true;
    lido.then((a) => vivo && setAmbiente(a));
    return () => { vivo = false; };
  }, []);
  return ambiente;
}

const FAIXAS = {
  hml: {
    icone: FlaskConical,
    titulo: "Homologação",
    texto: "Ambiente de teste: os pedidos daqui não valem e o banco é uma cópia.",
    classe: "bg-amber-400 text-amber-950",
    sigla: "HML",
  },
  dev: {
    icone: Wrench,
    titulo: "Desenvolvimento",
    texto: "Dados de exemplo, sem banco.",
    classe: "bg-zinc-800 text-zinc-100",
    sigla: "DEV",
  },
} as const;

export function FaixaAmbiente() {
  const ambiente = useAmbiente();
  const faixa = ambiente && ambiente !== "prod" ? FAIXAS[ambiente] : null;

  useEffect(() => {
    // a altura vira variável de CSS, para o que é "grudado" no topo descer junto
    document.documentElement.style.setProperty("--faixa", faixa ? `${ALTURA_FAIXA}px` : "0px");
    const base = document.title.replace(/^\[(HML|DEV)\] /, "");
    document.title = faixa ? `[${faixa.sigla}] ${base}` : base;
  }, [faixa]);

  if (!faixa) return null;
  const Icone = faixa.icone;
  return (
    <div role="status" aria-label={`Ambiente: ${faixa.titulo}`}
      style={{ height: ALTURA_FAIXA }}
      className={cn("sticky top-0 z-50 flex w-full items-center justify-center gap-2 px-4 text-xs", faixa.classe)}>
      <Icone className="size-3.5 shrink-0" />
      <span className="font-semibold uppercase tracking-wider">{faixa.titulo}</span>
      <span className="hidden truncate opacity-80 sm:inline">· {faixa.texto}</span>
    </div>
  );
}
