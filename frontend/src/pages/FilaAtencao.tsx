/* Administração › Fila de atenção: os pedidos parados porque uma automação deu erro.
   O admin vê o erro, os parâmetros enviados e as tentativas, corrige os dados que a
   automação usa e reexecuta; dando certo, o pedido segue sozinho. Ou encerra o pedido. */
import { AnimatePresence, motion } from "motion/react";
import {
  Ban, ChevronDown, CircleCheck, Clock, FileSearch, Lightbulb, PencilLine, RefreshCw, RotateCw, Search, ShieldAlert, Zap,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, type ItemAtencao, type TipoErroAtencao } from "@/api";
import { toast } from "@/components/ui/avisos";
import { Card, Input, Label, Skeleton, Textarea } from "@/components/ui/basicos";
import { Button } from "@/components/ui/button";
import { Segmentado } from "@/components/ui/escolhas";
import { Dialog, DialogContent } from "@/components/ui/sobreposicoes";
import { cn } from "@/lib/utils";
import { quando } from "./formatos";
import { CabecalhoPagina, SeloProtocolo, SeloSigla, SeloTeste, Vazio } from "./visual";

type FiltroErro = "todos" | TipoErroAtencao;

const TIPO_ERRO: Record<TipoErroAtencao, { rotulo: string; dica: string; cor: string }> = {
  negocio: {
    rotulo: "Regra de negócio",
    dica: "A procedure recusou os dados. Confira os dados abaixo e corrija antes de reexecutar.",
    cor: "bg-red-50 text-red-700 ring-red-200",
  },
  instabilidade: {
    rotulo: "Instabilidade",
    dica: "Tempo esgotado, conexão ou bloqueio no banco. Costuma resolver só reexecutando.",
    cor: "bg-amber-50 text-amber-800 ring-amber-200",
  },
  outro: {
    rotulo: "Outro erro",
    dica: "Veja o erro e os parâmetros enviados. Se for problema na procedure, avise quem cuida dela antes de reexecutar.",
    cor: "bg-zinc-100 text-zinc-700 ring-zinc-200",
  },
};

/** "há 5 min", "há 2 h", "há 3 dias". */
function ha(iso: string | null) {
  if (!iso) return "";
  const min = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (min < 1) return "agora há pouco";
  if (min < 60) return `há ${min} min`;
  const h = Math.round(min / 60);
  if (h < 24) return `há ${h} h`;
  const d = Math.round(h / 24);
  return `há ${d} dia${d > 1 ? "s" : ""}`;
}

const valorTexto = (v: unknown) => (v === null || v === undefined || v === "" ? "—" : typeof v === "string" ? v : JSON.stringify(v));

export default function FilaAtencao() {
  const [itens, setItens] = useState<ItemAtencao[] | null>(null);
  const [filtro, setFiltro] = useState<FiltroErro>("todos");
  const [busca, setBusca] = useState("");
  const [rodandoTodos, setRodandoTodos] = useState(false);
  const [confirmarTodos, setConfirmarTodos] = useState(false);
  const [params] = useSearchParams();
  const alvo = params.get("protocolo");

  const carregar = useCallback(async () => {
    try {
      setItens(await api.filaAtencao());
    } catch {
      toast.error("Não foi possível carregar a fila.");
      setItens([]);
    }
  }, []);
  useEffect(() => void carregar(), [carregar]);

  // aberto pelo sino: rola até o pedido
  useEffect(() => {
    if (!alvo || !itens) return;
    window.setTimeout(() => document.getElementById(`atencao-${alvo}`)?.scrollIntoView({ behavior: "smooth", block: "center" }), 100);
  }, [alvo, itens]);

  const mudou = (protocolo: string, novo: ItemAtencao | null) => {
    setItens((v) => (v ?? []).flatMap((i) => (i.protocolo !== protocolo ? [i] : novo ? [novo] : [])));
    window.dispatchEvent(new Event("bpm:atencao-mudou"));
  };

  const visiveis = useMemo(() => {
    const termo = busca.trim().toLowerCase().replace(/^#/, "");
    return (itens ?? []).filter((i) =>
      (filtro === "todos" || i.tipo_erro === filtro) &&
      (!termo || [i.protocolo, i.processo, i.nome_processo, i.solicitante, i.procedure ?? "", i.erro ?? ""].join(" ").toLowerCase().includes(termo)));
  }, [itens, filtro, busca]);

  const contagem = (t: TipoErroAtencao) => (itens ?? []).filter((i) => i.tipo_erro === t).length;
  const maisAntigo = (itens ?? [])[0];

  const reexecutarTodos = async () => {
    setConfirmarTodos(false);
    setRodandoTodos(true);
    let seguiram = 0;
    let falharam = 0;
    for (const i of visiveis) {
      try {
        const r = await api.reexecutar(i.protocolo);
        if (r.ok) seguiram++;
        else falharam++;
      } catch {
        falharam++;
      }
    }
    setRodandoTodos(false);
    await carregar();
    window.dispatchEvent(new Event("bpm:atencao-mudou"));
    if (seguiram) toast.success(`${seguiram} pedido${seguiram > 1 ? "s seguiram" : " seguiu"}.`);
    if (falharam) toast.error(`${falharam} falh${falharam > 1 ? "aram" : "ou"} de novo e continua${falharam > 1 ? "m" : ""} na fila.`);
  };

  return (
    <div className="flex flex-col gap-6">
      <CabecalhoPagina
        titulo="Fila de atenção"
        subtitulo="Pedidos parados porque uma automação deu erro. Corrija o que for preciso e reexecute: dando certo, o pedido segue sozinho."
        acoes={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => void carregar()}><RefreshCw /> Atualizar</Button>
            {visiveis.length > 1 && (
              <Button disabled={rodandoTodos} onClick={() => setConfirmarTodos(true)}>
                <RotateCw className={cn(rodandoTodos && "animate-spin")} /> Reexecutar todos ({visiveis.length})
              </Button>
            )}
          </div>
        }
      />

      {itens === null ? (
        <div className="flex flex-col gap-3">{[0, 1].map((i) => <Skeleton key={i} className="h-48 rounded-xl" />)}</div>
      ) : itens.length === 0 ? (
        <Vazio icone={CircleCheck} titulo="Nenhum pedido parado">
          Quando uma automação der erro, o pedido para na etapa e aparece aqui, e os admins recebem um aviso no sino.
        </Vazio>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Resumo icone={ShieldAlert} valor={itens.length} rotulo={itens.length === 1 ? "Pedido parado" : "Pedidos parados"} destaque />
            <Resumo icone={Ban} valor={contagem("negocio")} rotulo="Regra de negócio" />
            <Resumo icone={Zap} valor={contagem("instabilidade")} rotulo="Instabilidade" />
            <Resumo icone={Clock} valor={ha(maisAntigo?.ultima_falha ?? null).replace("há ", "") || "—"} rotulo="Parado há mais tempo" />
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="relative min-w-60 flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Protocolo, processo, quem pediu, procedure ou erro" className="pl-9" />
            </div>
            <Segmentado<FiltroErro>
              rotulo="Tipo de erro"
              valor={filtro}
              aoMudar={setFiltro}
              opcoes={[
                { valor: "todos", rotulo: "Todos" },
                { valor: "negocio", rotulo: "Regra de negócio" },
                { valor: "instabilidade", rotulo: "Instabilidade" },
                { valor: "outro", rotulo: "Outros" },
              ]}
            />
          </div>

          {visiveis.length === 0 ? (
            <Vazio icone={Search} titulo="Nada com esses filtros" />
          ) : (
            <ul className="flex flex-col gap-4">
              <AnimatePresence initial={false}>
                {visiveis.map((i) => (
                  <motion.li key={i.protocolo} layout exit={{ opacity: 0, x: 40, transition: { duration: 0.25 } }}>
                    <ItemFila item={i} destacado={i.protocolo === alvo} aoMudar={mudou} />
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
          )}
        </>
      )}

      <Dialog open={confirmarTodos} onOpenChange={setConfirmarTodos}>
        <DialogContent titulo={`Reexecutar ${visiveis.length} pedidos?`} className="max-w-md">
          <p className="-mt-1 text-sm text-muted-foreground">
            A automação de cada pedido da lista roda de novo, com os dados como estão. Os que derem certo seguem sozinhos; os outros continuam aqui.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setConfirmarTodos(false)}>Voltar</Button>
            <Button onClick={() => void reexecutarTodos()}><RotateCw /> Reexecutar todos</Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function Resumo({ icone: Icone, valor, rotulo, destaque }: { icone: typeof Clock; valor: number | string; rotulo: string; destaque?: boolean }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-border bg-card px-4 py-3 shadow-xs">
      <span className={cn("flex size-9 items-center justify-center rounded-lg", destaque ? "bg-red-50 text-red-600" : "bg-muted text-muted-foreground")}>
        <Icone className="size-4.5" />
      </span>
      <div className="flex flex-col">
        <strong className="text-xl leading-tight font-semibold tabular-nums">{valor}</strong>
        <span className="text-xs text-muted-foreground">{rotulo}</span>
      </div>
    </div>
  );
}

function ItemFila({ item: i, destacado, aoMudar }: {
  item: ItemAtencao;
  destacado: boolean;
  aoMudar: (protocolo: string, novo: ItemAtencao | null) => void;
}) {
  const [verParametros, setVerParametros] = useState(false);
  const [corrigindo, setCorrigindo] = useState(false);
  const [valores, setValores] = useState<Record<string, string>>(() => Object.fromEntries(i.campos.map((c) => [c.id, c.valor ?? ""])));
  const [rodando, setRodando] = useState(false);
  const [encerrando, setEncerrando] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const tipo = TIPO_ERRO[i.tipo_erro];

  const correcoes = Object.fromEntries(i.campos.filter((c) => (valores[c.id] ?? "") !== (c.valor ?? "")).map((c) => [c.id, valores[c.id]]));
  const nCorrecoes = Object.keys(correcoes).length;

  const reexecutar = async () => {
    setRodando(true);
    try {
      const r = await api.reexecutar(i.protocolo, correcoes);
      if (r.ok) {
        toast.success(`Pedido #${i.protocolo} seguiu`, { description: r.situacao });
        aoMudar(i.protocolo, null);
      } else {
        toast.error(`#${i.protocolo}: deu erro de novo`, { description: r.erro ?? undefined });
        const novo = (await api.filaAtencao()).find((x) => x.protocolo === i.protocolo) ?? null;
        aoMudar(i.protocolo, novo);
        if (novo) setValores(Object.fromEntries(novo.campos.map((c) => [c.id, c.valor ?? ""])));
      }
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Não foi possível reexecutar.");
    } finally {
      setRodando(false);
    }
  };

  const encerrar = async (ev: FormEvent) => {
    ev.preventDefault();
    setOcupado(true);
    try {
      await api.cancelarPedido(i.protocolo, motivo.trim());
      toast.success(`Pedido #${i.protocolo} encerrado.`);
      setEncerrando(false);
      aoMudar(i.protocolo, null);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Não foi possível encerrar.");
    } finally {
      setOcupado(false);
    }
  };

  return (
    <Card id={`atencao-${i.protocolo}`} className={cn("gap-4 transition-shadow hover:shadow-md", destacado && "ring-2 ring-primary/40")}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <SeloSigla>{i.processo}</SeloSigla>
            <SeloProtocolo>{i.protocolo}</SeloProtocolo>
            {i.teste && <SeloTeste />}
            <span className={cn("rounded-full px-2 py-0.5 text-xs font-medium ring-1", tipo.cor)}>{tipo.rotulo}</span>
          </div>
          <strong className="text-base font-semibold">{i.nome_processo}</strong>
          <span className="text-sm text-muted-foreground">
            Pedido por {i.solicitante} em {quando(i.criada_em)} · parou em <strong className="font-medium text-foreground">{i.etapa}</strong>
          </span>
        </div>
        <div className="flex flex-col items-end gap-1 text-right text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1 font-medium text-foreground"><Clock className="size-3.5" /> parado {ha(i.primeira_falha)}</span>
          <span>{i.tentativas} tentativa{i.tentativas > 1 ? "s" : ""} · última {quando(i.ultima_falha)}</span>
        </div>
      </div>

      <div className="flex flex-col gap-2 rounded-lg border border-red-200 bg-red-50/60 p-3">
        <span className="text-xs font-medium text-red-700">
          Erro em <code className="font-mono">{i.procedure ?? "?"}</code>
        </span>
        <code className="font-mono text-[13px] leading-relaxed break-words whitespace-pre-wrap text-red-900">{i.erro ?? "Sem mensagem de erro."}</code>
      </div>
      <p className="-mt-1 flex items-start gap-2 text-sm text-muted-foreground">
        <Lightbulb className="mt-0.5 size-4 shrink-0 text-amber-500" /> {tipo.dica}
      </p>

      <div className="flex flex-col gap-2">
        <button type="button" onClick={() => setVerParametros((v) => !v)}
          className="inline-flex w-fit items-center gap-1 text-sm font-medium text-marca hover:underline">
          <ChevronDown className={cn("size-4 transition-transform", verParametros && "rotate-180")} /> Parâmetros enviados ({Object.keys(i.parametros).length})
        </button>
        <AnimatePresence initial={false}>
          {verParametros && (
            <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
              <table className="w-full text-sm">
                <tbody>
                  {Object.entries(i.parametros).map(([k, v]) => (
                    <tr key={k} className="border-b border-border last:border-0">
                      <td className="w-1/3 py-1.5 pr-3 font-mono text-xs text-muted-foreground">{k}</td>
                      <td className="py-1.5 font-mono text-xs break-all">{valorTexto(v)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {i.campos.length > 0 && (
        <div className="flex flex-col gap-3">
          <button type="button" onClick={() => setCorrigindo((v) => !v)}
            className="inline-flex w-fit items-center gap-1 text-sm font-medium text-marca hover:underline">
            <PencilLine className="size-4" /> {corrigindo ? "Esconder a correção" : "Corrigir dados do pedido"}
            {nCorrecoes > 0 && <span className="rounded-full bg-primary/10 px-1.5 text-xs">{nCorrecoes}</span>}
          </button>
          <AnimatePresence initial={false}>
            {corrigindo && (
              <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                <div className="flex flex-col gap-3 rounded-lg bg-muted/50 p-3">
                  <p className="text-xs text-muted-foreground">
                    Só os dados que esta automação usa. O que mudar fica no histórico do pedido, com o valor de antes.
                  </p>
                  <div className="grid gap-3 sm:grid-cols-2">
                    {i.campos.map((c) => {
                      const alterado = (valores[c.id] ?? "") !== (c.valor ?? "");
                      return (
                        <div key={c.id} className="flex flex-col gap-1">
                          <Label htmlFor={`corr-${i.protocolo}-${c.id}`} className="flex items-center gap-2">
                            {c.rotulo} <code className="font-mono text-[11px] font-normal text-muted-foreground">{c.parametro}</code>
                          </Label>
                          <Input id={`corr-${i.protocolo}-${c.id}`} value={valores[c.id] ?? ""}
                            onChange={(e) => setValores((v) => ({ ...v, [c.id]: e.target.value }))}
                            className={cn("bg-card", alterado && "border-primary ring-2 ring-primary/15")} />
                          {alterado && <span className="text-xs text-muted-foreground">Antes: {c.valor || "—"}</span>}
                        </div>
                      );
                    })}
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-end gap-2 border-t border-border pt-4">
        <Button variant="ghost" className="text-destructive hover:text-destructive" onClick={() => setEncerrando(true)}><Ban /> Encerrar pedido</Button>
        <Button variant="outline" asChild>
          <Link to={`/admin/protocolos/${i.protocolo}`}><FileSearch /> Ver protocolo</Link>
        </Button>
        <Button disabled={rodando} onClick={() => void reexecutar()}>
          <RotateCw className={cn(rodando && "animate-spin")} /> {nCorrecoes ? "Corrigir e reexecutar" : "Reexecutar"}
        </Button>
      </div>

      <Dialog open={encerrando} onOpenChange={setEncerrando}>
        <DialogContent titulo={`Encerrar o pedido #${i.protocolo}?`} className="max-w-lg">
          <form onSubmit={(e) => void encerrar(e)} className="flex flex-col gap-4">
            <p className="-mt-1 text-sm text-muted-foreground">
              O pedido fica cancelado e sai da fila. Quem pediu recebe um aviso com o motivo. Não dá para desfazer.
            </p>
            <div className="flex flex-col gap-2">
              <Label htmlFor={`motivo-${i.protocolo}`}>Motivo</Label>
              <Textarea id={`motivo-${i.protocolo}`} required autoFocus rows={3} maxLength={2000}
                placeholder="Ex.: a alteração já foi feita direto no sistema da loja"
                value={motivo} onChange={(e) => setMotivo(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setEncerrando(false)}>Voltar</Button>
              <Button type="submit" variant="destructive" disabled={ocupado || !motivo.trim()}><Ban /> Encerrar pedido</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </Card>
  );
}
