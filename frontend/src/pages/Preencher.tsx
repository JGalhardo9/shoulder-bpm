import { AnimatePresence, motion } from "motion/react";
import {
  ArrowLeft, ArrowRight, Check, CircleAlert, CloudCheck, Cog, History, Pencil, Send, ThumbsUp, UserRound,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ErrosDeCampo, type Campo, type Processo } from "../api";
import CampoFormulario from "../formulario/CampoFormulario";
import { aplicarValores, errosDoPasso, visivel, vazio, type Respostas } from "../formulario/condicoes";
import { Card, Skeleton } from "@/components/ui/basicos";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { SeloHomologacao, SeloSigla } from "./visual";

const chaveRascunho = (codigo: string) => `bpm.rascunho.${codigo}`;

function lerRascunho(codigo: string): Respostas | null {
  try {
    const bruto = localStorage.getItem(chaveRascunho(codigo));
    return bruto ? (JSON.parse(bruto) as Respostas) : null;
  } catch {
    return null;
  }
}

function salvarRascunho(codigo: string, r: Respostas | null) {
  try {
    if (r) localStorage.setItem(chaveRascunho(codigo), JSON.stringify(r));
    else localStorage.removeItem(chaveRascunho(codigo));
  } catch {
    /* navegador sem armazenamento: segue sem rascunho */
  }
}

function textoResposta(campo: Campo, v: unknown, rotulosLista: Record<string, string>) {
  if (vazio(v)) return "—";
  if (campo.tipo === "lista") return rotulosLista[campo.id] ?? String(v);
  if (campo.tipo === "escolha_unica") return campo.opcoes.find((o) => o.valor === v)?.rotulo ?? String(v);
  if (campo.tipo === "escolha_multipla")
    return (v as string[]).map((x) => campo.opcoes.find((o) => o.valor === x)?.rotulo ?? x).join(", ");
  if (campo.tipo === "data" && typeof v === "string") return v.split("-").reverse().join("/");
  if (campo.tipo === "anexo" && Array.isArray(v)) return v.map((a: { nome: string }) => a.nome).join(", ");
  if (campo.tipo === "tabela" && Array.isArray(v)) return `${v.length} linha${v.length === 1 ? "" : "s"}`;
  return String(v);
}

export default function Preencher() {
  const { codigo = "" } = useParams();
  const [processo, setProcesso] = useState<Processo | null>(null);
  const [respostas, setRespostas] = useState<Respostas>({});
  const [rotulosLista, setRotulosLista] = useState<Record<string, string>>({});
  const [passo, setPasso] = useState(0);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erroGeral, setErroGeral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [enviado, setEnviado] = useState(false);
  const navigate = useNavigate();
  // lido uma única vez, antes de qualquer salvamento
  const [rascunho] = useState(() => lerRascunho(codigo));
  const [alterado, setAlterado] = useState(false);

  useEffect(() => {
    api
      .processo(codigo)
      .then((p) => {
        const iniciais: Respostas = {};
        for (const passo of p.formulario.passos)
          for (const s of passo.secoes)
            for (const c of s.campos) if (c.padrao !== null) iniciais[c.id] = c.padrao;
        // campos somente leitura sempre com o valor atual do sistema
        const somenteLeitura = Object.fromEntries(
          p.formulario.passos.flatMap((ps) => ps.secoes.flatMap((s) => s.campos))
            .filter((c) => c.somenteLeitura).map((c) => [c.id, c.padrao]),
        );
        const todos = p.formulario.passos.flatMap((ps) => ps.secoes.flatMap((s) => s.campos));
        const respostas = { ...iniciais, ...(rascunho ?? {}), ...somenteLeitura };
        // regras de valor automático que dependem de respostas que já vêm preenchidas
        setRespostas(aplicarValores(todos, respostas, Object.keys(respostas)));
        setProcesso(p);
      })
      .catch(() => setErroGeral("Processo não encontrado."));
  }, [codigo, rascunho]);

  // salvamento automático do rascunho neste navegador (só depois de a pessoa mexer)
  useEffect(() => {
    if (processo && alterado && !enviado) salvarRascunho(codigo, respostas);
  }, [codigo, processo, respostas, alterado, enviado]);

  const guardarRotulo = useCallback(
    (id: string, rotulo: string) => setRotulosLista((m) => (m[id] === rotulo ? m : { ...m, [id]: rotulo })),
    [],
  );

  const passos = processo?.formulario.passos ?? [];
  const naRevisao = passo === passos.length;
  const camposDoPasso = useMemo(
    () => (naRevisao ? [] : (passos[passo]?.secoes.flatMap((s) => s.campos) ?? [])),
    [passos, passo, naRevisao],
  );

  if (erroGeral && !processo)
    return <p className="rounded-lg border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">{erroGeral}</p>;
  if (!processo) return <div className="flex flex-col gap-4"><Skeleton className="h-44 rounded-xl" /><Skeleton className="h-72 rounded-xl" /></div>;

  const mudar = (id: string, valor: unknown, extras?: Record<string, unknown>) => {
    setAlterado(true);
    setRespostas((r) => {
      const novo = { ...r, [id]: valor };
      const todos = passos.flatMap((p) => p.secoes.flatMap((s) => s.campos));
      const campo = todos.find((c) => c.id === id);
      const mudaram = [id];
      if (campo?.lista && extras) {
        for (const [coluna, destino] of Object.entries(campo.lista.preenche)) {
          if (!destino) continue; // saída ainda sem componente
          novo[destino] = extras[coluna] ?? "";
          mudaram.push(destino);
        }
      }
      return aplicarValores(todos, novo, mudaram);
    });
    setErros((e) => {
      const { [id]: _removido, ...resto } = e;
      return resto;
    });
  };

  const avancar = () => {
    const e = errosDoPasso(camposDoPasso, respostas);
    setErros(e);
    if (Object.keys(e).length === 0) {
      setPasso((p) => p + 1);
      window.scrollTo({ top: 0 });
    } else {
      document.getElementById(`campo-${Object.keys(e)[0]}`)?.focus();
    }
  };

  const enviar = async () => {
    setEnviando(true);
    setErroGeral(null);
    try {
      const { protocolo } = await api.enviar(codigo, respostas);
      setEnviado(true);
      salvarRascunho(codigo, null);
      navigate(`/pedidos/${protocolo}`, { state: { enviado: true } });
    } catch (err) {
      if (err instanceof ErrosDeCampo) {
        setErros(err.campos);
        const primeiro = passos.findIndex((p) =>
          p.secoes.some((s) => s.campos.some((c) => c.id in err.campos)),
        );
        if (primeiro >= 0) setPasso(primeiro);
      }
      setErroGeral((err as Error).message);
    } finally {
      setEnviando(false);
    }
  };

  const descartar = () => {
    salvarRascunho(codigo, null);
    window.location.reload();
  };

  const etapasHumanas = processo.etapas.filter((e) => e.tipo !== "inicio" && e.tipo !== "fim");

  return (
    <div className="flex flex-col gap-6 pb-4">
      {/* ---------- cabeçalho com os passos ---------- */}
      <Card className="gap-5">
        <Link to="/processos" className="voltar self-start"><ArrowLeft aria-hidden="true" /> Processos</Link>
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <SeloSigla>{processo.codigo}</SeloSigla>
            {processo.homologacao && <SeloHomologacao rotulo={processo.homologacao} />}
            {processo.area}
          </div>
          <h1 className="text-3xl font-semibold tracking-tight">{processo.nome}</h1>
        </div>
        <ol className="flex flex-wrap gap-2" aria-label="Passos do formulário">
          {[...passos.map((p, i) => p.titulo || `Aba ${i + 1}`), "Resumo"].map((titulo, i) => {
            const feito = i < passo;
            const atual = i === passo;
            return (
              <li key={i} aria-current={atual ? "step" : undefined} className="min-w-36 flex-1">
                <button type="button" disabled={!feito} onClick={() => setPasso(i)}
                  className={cn("flex w-full flex-col gap-2 text-left", feito && "cursor-pointer")}>
                  <span className={cn("h-1.5 w-full rounded-full transition-colors",
                    atual ? "bg-primary" : feito ? "bg-primary/40" : "bg-muted")} />
                  <span className={cn("flex items-center gap-2 text-sm",
                    atual ? "font-semibold text-foreground" : "text-muted-foreground", feito && "hover:text-foreground")}>
                    <span className={cn("flex size-5 shrink-0 items-center justify-center rounded-full text-[11px] font-semibold",
                      atual ? "bg-primary text-white" : feito ? "bg-primary/15 text-primary" : "bg-muted text-muted-foreground")}>
                      {feito ? <Check className="size-3" strokeWidth={3} /> : i + 1}
                    </span>
                    <span className="truncate">{titulo}</span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
        {rascunho && passo === 0 && (
          <p className="flex flex-wrap items-center gap-2 rounded-lg bg-primary/5 px-3 py-2 text-sm text-muted-foreground">
            <History className="size-4 text-primary" /> Recuperamos o rascunho que você começou.
            <button type="button" className="font-medium text-primary hover:underline" onClick={descartar}>Começar do zero</button>
          </p>
        )}
      </Card>

      {erroGeral && (
        <p role="alert" className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
          <CircleAlert className="size-4 shrink-0" /> {erroGeral}
        </p>
      )}

      {/* ---------- blocos da aba ---------- */}
      <AnimatePresence mode="wait">
        <motion.div key={passo} className="flex flex-col gap-6"
          initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -12 }} transition={{ duration: 0.18 }}>
          {!naRevisao &&
            passos[passo].secoes.map((secao, i) => {
              const campos = secao.campos.filter((c) => visivel(c, respostas));
              if (campos.length === 0) return null;
              return (
                <Card key={i}>
                  {secao.titulo && <h2 className="border-b border-border/70 pb-3 text-lg font-semibold">{secao.titulo}</h2>}
                  <div className="grade-form">
                    {campos.map((c) => (
                      <CampoFormulario key={c.id} codigo={codigo} campo={c} respostas={respostas}
                        erro={erros[c.id]} aoMudar={mudar} aoRotulo={guardarRotulo} />
                    ))}
                  </div>
                </Card>
              );
            })}

          {naRevisao && (
            <>
              {passos.map((p, i) => (
                <Card key={i}>
                  <div className="flex items-center justify-between gap-3 border-b border-border/70 pb-3">
                    <h2 className="text-lg font-semibold">{p.titulo || `Aba ${i + 1}`}</h2>
                    <Button variant="ghost" size="sm" onClick={() => setPasso(i)}><Pencil /> Alterar</Button>
                  </div>
                  <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
                    {p.secoes.flatMap((s) => s.campos)
                      .filter((c) => c.tipo !== "informativo" && c.tipo !== "consulta" && visivel(c, respostas))
                      .map((c) => (
                        <div key={c.id} className="flex min-w-0 flex-col gap-0.5">
                          <dt className="text-xs text-muted-foreground">{c.rotulo}</dt>
                          <dd className="text-sm font-medium break-words">{textoResposta(c, respostas[c.id], rotulosLista)}</dd>
                        </div>
                      ))}
                  </dl>
                </Card>
              ))}
              <Card>
                <h2 className="text-lg font-semibold">Depois de enviar</h2>
                <ol className="flex flex-col">
                  {etapasHumanas.map((e, i) => {
                    const auto = e.tipo === "automacao";
                    const Icone = auto ? Cog : e.tipo === "aprovacao" ? ThumbsUp : UserRound;
                    return (
                      <li key={e.id} className="relative flex gap-4 pb-4 last:pb-0">
                        {i < etapasHumanas.length - 1 && (
                          <span aria-hidden="true" className="absolute top-8 bottom-0 left-[15px] w-0.5 bg-border" />
                        )}
                        <span className={cn("relative z-10 flex size-8 shrink-0 items-center justify-center rounded-full",
                          auto ? "bg-muted text-muted-foreground" : "bg-primary/10 text-primary")}>
                          <Icone className="size-4" />
                        </span>
                        <span className="flex min-w-0 flex-col pt-1">
                          <strong className="text-[15px] font-medium">{e.titulo}</strong>
                          <span className="text-sm text-muted-foreground">
                            {auto
                              ? "Automática, feita pelo sistema"
                              : `${e.responsavel?.descricao ?? "Responsável"}${
                                  e.prazoDiasUteis !== null ? ` · prazo de ${e.prazoDiasUteis} dia${e.prazoDiasUteis === 1 ? "" : "s"} útil${e.prazoDiasUteis === 1 ? "" : "s"}` : ""
                                }`}
                          </span>
                        </span>
                      </li>
                    );
                  })}
                </ol>
              </Card>
            </>
          )}
        </motion.div>
      </AnimatePresence>

      {/* ---------- ações ---------- */}
      <div className="sticky bottom-3 z-20 flex items-center gap-3 rounded-xl border border-border bg-card/95 px-4 py-3 shadow-[0_12px_32px_-16px_rgba(0,0,0,0.25)] backdrop-blur">
        {passo > 0 && (
          <Button variant="outline" onClick={() => { setPasso((p) => p - 1); window.scrollTo({ top: 0 }); }}>
            <ArrowLeft /> Voltar
          </Button>
        )}
        <span className="ml-auto hidden items-center gap-1.5 text-xs text-muted-foreground sm:inline-flex">
          <CloudCheck className="size-4" /> Rascunho salvo automaticamente
        </span>
        {naRevisao ? (
          <Button size="lg" className="ml-auto sm:ml-0" disabled={enviando} onClick={enviar}>
            <Send /> {enviando ? "Enviando…" : "Enviar solicitação"}
          </Button>
        ) : (
          <Button size="lg" className="ml-auto sm:ml-0" onClick={avancar}>
            Continuar <ArrowRight />
          </Button>
        )}
      </div>
    </div>
  );
}
