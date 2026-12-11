/* Administração › Fila de atenção: os pedidos parados porque uma automação deu erro.
   Uma linha por pedido, com o erro em texto simples; ao abrir, corrigir os dados que a
   automação usa, os detalhes técnicos e as ações (reexecutar, ver protocolo, encerrar). */
import { AnimatePresence, motion } from "motion/react";
import { ArrowRight, Ban, ChevronDown, CircleCheck, FileSearch, PencilLine, RefreshCw, RotateCw, Search, Undo2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, type ItemAtencao, type TipoErroAtencao } from "@/api";
import { toast } from "@/components/ui/avisos";
import { Card, Input, Label, Skeleton, Textarea } from "@/components/ui/basicos";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/sobreposicoes";
import { cn } from "@/lib/utils";
import { quando } from "./formatos";
import { CabecalhoPagina, SeloSigla, SeloTeste, Vazio } from "./visual";

const DICA: Record<TipoErroAtencao, string> = {
  negocio: "A procedure recusou os dados. Confira os dados abaixo; se algum estiver errado, use \"Alterar dados\".",
  instabilidade: "Parece instabilidade no banco. Costuma resolver só reexecutando.",
  outro: "Veja os detalhes técnicos. Se for problema na procedure, avise quem cuida dela.",
};

/** A mensagem do banco sem o cabeçalho técnico ("Msg 50000, Level 16, …:"), começando com
 *  maiúscula e terminando com ponto. */
export function erroLegivel(erro: string | null) {
  if (!erro) return "Erro sem mensagem.";
  let t = erro.replace(/^\s*(\[[^\]]*\]\s*)*/, "");
  t = t.replace(/^Msg\s*\d+(,\s*(Level|State|Procedure|Line)\s*[^,:]+)*\s*:?\s*/i, "").trim();
  if (!t) return erro;
  t = t.charAt(0).toUpperCase() + t.slice(1);
  return /[.!?]$/.test(t) ? t : `${t}.`;
}

/** "há 5 min", "há 2 h", "há 3 dias". */
function ha(iso: string | null) {
  if (!iso) return "";
  const min = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
  if (min < 1) return "agora";
  if (min < 60) return `há ${min} min`;
  const h = Math.round(min / 60);
  if (h < 24) return `há ${h} h`;
  const d = Math.round(h / 24);
  return `há ${d} dia${d > 1 ? "s" : ""}`;
}

const valorTexto = (v: unknown) => (v === null || v === undefined || v === "" ? "—" : typeof v === "string" ? v : JSON.stringify(v));

export default function FilaAtencao() {
  const [itens, setItens] = useState<ItemAtencao[] | null>(null);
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

  const mudou = (protocolo: string, novo: ItemAtencao | null) => {
    setItens((v) => (v ?? []).flatMap((i) => (i.protocolo !== protocolo ? [i] : novo ? [novo] : [])));
    window.dispatchEvent(new Event("bpm:atencao-mudou"));
  };

  const visiveis = useMemo(() => {
    const termo = busca.trim().toLowerCase().replace(/^#/, "");
    return (itens ?? []).filter((i) =>
      !termo || [i.protocolo, i.processo, i.nome_processo, i.solicitante, i.procedure ?? "", i.erro ?? ""].join(" ").toLowerCase().includes(termo));
  }, [itens, busca]);

  const reexecutarTodos = async () => {
    setConfirmarTodos(false);
    setRodandoTodos(true);
    let seguiram = 0;
    let falharam = 0;
    for (const i of visiveis) {
      try {
        if ((await api.reexecutar(i.protocolo)).ok) seguiram++;
        else falharam++;
      } catch {
        falharam++;
      }
    }
    setRodandoTodos(false);
    await carregar();
    window.dispatchEvent(new Event("bpm:atencao-mudou"));
    if (seguiram) toast.success(`${seguiram} pedido${seguiram > 1 ? "s seguiram" : " seguiu"}.`);
    if (falharam) toast.error(`${falharam} continua${falharam > 1 ? "m" : ""} com erro.`);
  };

  const total = itens?.length ?? 0;
  return (
    <div className="flex flex-col gap-6">
      <CabecalhoPagina
        titulo="Fila de atenção"
        subtitulo="Pedidos parados porque uma automação deu erro. Reexecute e o pedido segue sozinho."
        acoes={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => void carregar()}><RefreshCw /> Atualizar</Button>
            {visiveis.length > 1 && (
              <Button variant="outline" disabled={rodandoTodos} onClick={() => setConfirmarTodos(true)}>
                <RotateCw className={cn(rodandoTodos && "animate-spin")} /> Reexecutar todos
              </Button>
            )}
          </div>
        }
      />

      {itens === null ? (
        <Skeleton className="h-40 rounded-xl" />
      ) : total === 0 ? (
        <Vazio icone={CircleCheck} titulo="Nenhum pedido parado">
          Quando uma automação der erro, o pedido aparece aqui e os admins recebem um aviso no sino.
        </Vazio>
      ) : (
        <Card className="gap-0 p-0">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-5 py-3">
            <span className="text-sm font-medium">
              {total} pedido{total > 1 ? "s" : ""} parado{total > 1 ? "s" : ""}
            </span>
            {total > 4 && (
              <div className="relative w-full max-w-72">
                <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar" className="h-9 pl-9" />
              </div>
            )}
          </div>
          {visiveis.length === 0 ? (
            <p className="px-5 py-8 text-center text-sm text-muted-foreground">Nada encontrado.</p>
          ) : (
            <ul className="divide-y divide-border">
              <AnimatePresence initial={false}>
                {visiveis.map((i) => (
                  <motion.li key={i.protocolo} layout exit={{ opacity: 0, height: 0, transition: { duration: 0.2 } }}>
                    <Linha item={i} abertoDeInicio={i.protocolo === alvo} aoMudar={mudou} />
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
          )}
        </Card>
      )}

      <Dialog open={confirmarTodos} onOpenChange={setConfirmarTodos}>
        <DialogContent titulo={`Reexecutar ${visiveis.length} pedidos?`} className="max-w-md">
          <p className="-mt-1 text-sm text-muted-foreground">
            A automação de cada um roda de novo, com os dados como estão. Os que derem certo seguem sozinhos; os outros continuam aqui.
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

function Linha({ item: i, abertoDeInicio, aoMudar }: {
  item: ItemAtencao;
  abertoDeInicio: boolean;
  aoMudar: (protocolo: string, novo: ItemAtencao | null) => void;
}) {
  const [aberto, setAberto] = useState(abertoDeInicio);
  const [editando, setEditando] = useState(false); // os dados só mudam depois de "Alterar dados"
  const [confirmando, setConfirmando] = useState(false);
  const [valores, setValores] = useState<Record<string, string>>(() => Object.fromEntries(i.campos.map((c) => [c.id, c.valor ?? ""])));
  const [rodando, setRodando] = useState(false);
  const [encerrando, setEncerrando] = useState(false);
  const [motivo, setMotivo] = useState("");
  const [ocupado, setOcupado] = useState(false);

  useEffect(() => {
    if (abertoDeInicio) {
      window.setTimeout(() => document.getElementById(`atencao-${i.protocolo}`)?.scrollIntoView({ behavior: "smooth", block: "center" }), 150);
    }
  }, [abertoDeInicio, i.protocolo]);

  const alterados = editando ? i.campos.filter((c) => (valores[c.id] ?? "") !== (c.valor ?? "")) : [];
  const correcoes = Object.fromEntries(alterados.map((c) => [c.id, valores[c.id]]));
  const nCorrecoes = alterados.length;
  const original = () => Object.fromEntries(i.campos.map((c) => [c.id, c.valor ?? ""]));
  const descartar = () => {
    setValores(original());
    setEditando(false);
  };
  // com dados alterados, pede confirmação mostrando o que muda
  const pedirReexecucao = () => (nCorrecoes ? setConfirmando(true) : void reexecutar());

  const reexecutar = async () => {
    setConfirmando(false);
    setRodando(true);
    try {
      const r = await api.reexecutar(i.protocolo, correcoes);
      if (r.ok) {
        toast.success(`Pedido #${i.protocolo} seguiu`, { description: r.situacao });
        setEditando(false);
        aoMudar(i.protocolo, null);
      } else {
        toast.error(`#${i.protocolo} continua com erro`, { description: erroLegivel(r.erro) });
        const novo = (await api.filaAtencao()).find((x) => x.protocolo === i.protocolo) ?? null;
        aoMudar(i.protocolo, novo);
        if (novo) setValores(Object.fromEntries(novo.campos.map((c) => [c.id, c.valor ?? ""])));
        setEditando(false);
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
    <div id={`atencao-${i.protocolo}`} className={cn("transition-colors", aberto ? "bg-muted/30" : "hover:bg-muted/40")}>
      {/* resumo: sempre visível */}
      <div className="flex items-start gap-4 px-5 py-4">
        <span className="mt-1.5 size-2.5 shrink-0 rounded-full bg-red-500 ring-4 ring-red-100" aria-hidden="true" />
        <button type="button" onClick={() => setAberto((v) => !v)} aria-expanded={aberto} className="flex min-w-0 flex-1 flex-col gap-1 text-left">
          <span className="flex flex-wrap items-center gap-2 text-sm">
            <SeloSigla>{i.processo}</SeloSigla>
            <strong className="font-semibold tabular-nums">#{i.protocolo}</strong>
            <span className="truncate text-muted-foreground">{i.nome_processo}</span>
            {i.teste && <SeloTeste />}
          </span>
          <span className="text-[15px] text-foreground">{erroLegivel(i.erro)}</span>
          <span className="text-xs text-muted-foreground">
            Parou em {i.etapa} · pedido por {i.solicitante} · {ha(i.primeira_falha)}
            {i.tentativas > 1 && ` · ${i.tentativas} tentativas`}
          </span>
        </button>
        <div className="flex shrink-0 items-center gap-1">
          <Button size="sm" disabled={rodando} onClick={pedirReexecucao}>
            <RotateCw className={cn(rodando && "animate-spin")} /> {nCorrecoes ? "Corrigir e reexecutar" : "Reexecutar"}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setAberto((v) => !v)} aria-label={aberto ? "Fechar" : "Abrir os detalhes"}>
            <ChevronDown className={cn("transition-transform", aberto && "rotate-180")} />
          </Button>
        </div>
      </div>

      {/* detalhes: corrigir, técnico e ações */}
      <AnimatePresence initial={false}>
        {aberto && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="flex flex-col gap-5 pr-5 pb-5 pl-[46px]">
              <p className="text-sm text-muted-foreground">{DICA[i.tipo_erro]}</p>

              {i.campos.length > 0 && (
                <section className="flex flex-col gap-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-medium">Dados que a automação usa</h3>
                    {editando ? (
                      <Button size="sm" variant="ghost" onClick={descartar}><Undo2 /> Descartar alterações</Button>
                    ) : (
                      <Button size="sm" variant="outline" onClick={() => setEditando(true)}><PencilLine /> Alterar dados</Button>
                    )}
                  </div>
                  {editando ? (
                    <div className="flex flex-col gap-3 rounded-lg border border-amber-200 bg-amber-50/50 p-3">
                      <p className="text-xs text-amber-800">
                        Você está alterando os dados do pedido. Só mude o que tiver certeza: a mudança fica no histórico, com o valor de antes e o seu nome.
                      </p>
                      <div className="grid gap-3 sm:grid-cols-2">
                        {i.campos.map((c) => {
                          const alterado = (valores[c.id] ?? "") !== (c.valor ?? "");
                          return (
                            <div key={c.id} className="flex flex-col gap-1">
                              <Label htmlFor={`corr-${i.protocolo}-${c.id}`} className="text-xs font-normal text-muted-foreground">{c.rotulo}</Label>
                              <Input id={`corr-${i.protocolo}-${c.id}`} value={valores[c.id] ?? ""}
                                onChange={(e) => setValores((v) => ({ ...v, [c.id]: e.target.value }))}
                                className={cn("h-9 bg-card", alterado && "border-primary ring-2 ring-primary/15")} />
                              {alterado && <span className="text-xs text-muted-foreground">Antes: {c.valor || "—"}</span>}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ) : (
                    <dl className="grid gap-x-6 gap-y-2 rounded-lg border border-border bg-card px-4 py-3 sm:grid-cols-2">
                      {i.campos.map((c) => (
                        <div key={c.id} className="flex min-w-0 flex-col">
                          <dt className="text-xs text-muted-foreground">{c.rotulo}</dt>
                          <dd className="truncate text-sm">{c.valor || "—"}</dd>
                        </div>
                      ))}
                    </dl>
                  )}
                </section>
              )}

              <details className="group rounded-lg border border-border bg-card">
                <summary className="flex cursor-pointer list-none items-center gap-1.5 px-3 py-2 text-sm text-muted-foreground hover:text-foreground">
                  <ChevronDown className="size-4 transition-transform group-open:rotate-180" /> Detalhes técnicos
                </summary>
                <div className="flex flex-col gap-3 border-t border-border px-3 py-3 text-xs">
                  <div className="flex flex-col gap-1">
                    <span className="text-muted-foreground">Procedure</span>
                    <code className="font-mono">{i.procedure ?? "—"}</code>
                  </div>
                  <div className="flex flex-col gap-1">
                    <span className="text-muted-foreground">Mensagem do banco</span>
                    <code className="rounded-md bg-muted px-2 py-1.5 font-mono break-words whitespace-pre-wrap">{i.erro ?? "—"}</code>
                  </div>
                  <div className="flex flex-col gap-1">
                    <span className="text-muted-foreground">Parâmetros enviados</span>
                    <table className="w-full">
                      <tbody>
                        {Object.entries(i.parametros).map(([k, v]) => (
                          <tr key={k} className="border-b border-border last:border-0">
                            <td className="w-2/5 py-1 pr-3 font-mono text-muted-foreground">{k}</td>
                            <td className="py-1 font-mono break-all">{valorTexto(v)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <span className="text-muted-foreground">
                    {i.tentativas} tentativa{i.tentativas > 1 ? "s" : ""} · primeira {quando(i.primeira_falha)} · última {quando(i.ultima_falha)}
                  </span>
                </div>
              </details>

              <div className="flex flex-wrap items-center gap-2">
                <Button size="sm" variant="outline" asChild>
                  <Link to={`/admin/protocolos/${i.protocolo}`}><FileSearch /> Ver protocolo</Link>
                </Button>
                <Button size="sm" variant="ghost" className="text-destructive hover:bg-destructive/10 hover:text-destructive" onClick={() => setEncerrando(true)}>
                  <Ban /> Encerrar pedido
                </Button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      <Dialog open={confirmando} onOpenChange={setConfirmando}>
        <DialogContent titulo={`Alterar os dados do pedido #${i.protocolo} e reexecutar?`} className="max-w-lg">
          <p className="-mt-1 text-sm text-muted-foreground">
            Estes dados do pedido vão mudar antes de a automação rodar de novo. A mudança fica no histórico e não dá para desfazer por aqui.
          </p>
          <ul className="flex flex-col gap-2 rounded-lg border border-border p-3 text-sm">
            {alterados.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center gap-2">
                <span className="text-muted-foreground">{c.rotulo}:</span>
                <span className="line-through decoration-zinc-400">{c.valor || "—"}</span>
                <ArrowRight className="size-3.5 text-muted-foreground" />
                <strong className="font-medium">{valores[c.id] || "—"}</strong>
              </li>
            ))}
          </ul>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setConfirmando(false)}>Voltar</Button>
            <Button onClick={() => void reexecutar()}><RotateCw /> Alterar e reexecutar</Button>
          </div>
        </DialogContent>
      </Dialog>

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
    </div>
  );
}
