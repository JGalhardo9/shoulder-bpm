import { AlertTriangle, ArrowRight, CheckCircle2, ChevronRight, CircleOff, Database, FlaskConical, Loader2, Play, RefreshCw, Search, TriangleAlert } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { api, type AtualizacaoFontes, type Fontes, type MudancaFonte, type ObjetoFonte, type TesteFonte, type UsoFonte } from "@/api";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/avisos";
import { Card, Checkbox, Input, Label, Skeleton, Textarea } from "@/components/ui/basicos";
import { Segmentado } from "@/components/ui/escolhas";
import {
  Dialog,
  DialogContent,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  SheetContent,
} from "@/components/ui/sobreposicoes";
import { CabecalhoPagina, Vazio } from "@/pages/visual";
import { cn } from "@/lib/utils";

const formatoData = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });

const OBJETO: Record<ObjetoFonte["objeto"], string> = { proc: "Proc", view: "View", tabela: "Tabela", funcao: "Função" };

const USO: Record<UsoFonte, { rotulo: string; ajuda: string; cor: string }> = {
  lista: { rotulo: "Lista", ajuda: "Opções de um campo ou valor que aparece sozinho (só lê)", cor: "bg-indigo-50 text-indigo-700 ring-indigo-200" },
  consulta: { rotulo: "Retorno de botão", ajuda: "A pessoa aperta um botão e o resultado preenche campos (só lê)", cor: "bg-zinc-100 text-zinc-700 ring-zinc-200" },
  acao: { rotulo: "Ação", ajuda: "Automação do fluxo (grava dados)", cor: "bg-amber-50 text-amber-800 ring-amber-200" },
  responsavel: { rotulo: "Responsável", ajuda: "Diz quem faz a etapa", cor: "bg-emerald-50 text-emerald-700 ring-emerald-200" },
};

type Filtro = "todos" | "habilitados" | "desabilitados";

function SeloUso({ uso }: { uso: UsoFonte }) {
  return (
    <span className={cn("inline-flex rounded-md px-2 py-0.5 text-[11px] font-semibold whitespace-nowrap ring-1", USO[uso].cor)}>
      {USO[uso].rotulo}
    </span>
  );
}

/** Liga e desliga (habilitada no catálogo). */
function Chave({ ligada, aoMudar, rotulo, ocupada }: { ligada: boolean; aoMudar: () => void; rotulo: string; ocupada?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={ligada}
      aria-label={rotulo}
      disabled={ocupada}
      style={{ width: 36, minWidth: 36, height: 20 }}
      onClick={(e) => {
        e.stopPropagation();
        aoMudar();
      }}
      className={cn(
        "relative inline-flex shrink-0 items-center rounded-full p-0 transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/40 disabled:opacity-60",
        ligada ? "bg-primary" : "bg-zinc-300 hover:bg-zinc-400",
      )}
    >
      <motion.span
        initial={false}
        animate={{ x: ligada ? 18 : 2 }}
        transition={{ type: "spring", stiffness: 500, damping: 32 }}
        className="size-4 rounded-full bg-white shadow"
      />
    </button>
  );
}

function Lista({ itens, vazio = "—" }: { itens: string[]; vazio?: string }) {
  if (itens.length === 0) return <span className="text-sm text-muted-foreground">{vazio}</span>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {itens.map((x) => (
        <code key={x} className="rounded-md bg-muted px-1.5 py-0.5 font-mono text-xs">{x}</code>
      ))}
    </div>
  );
}

function Titulo({ children }: { children: string }) {
  return <span className="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">{children}</span>;
}

type Problema = {
  id: string;
  nivel: "erro" | "aviso";
  titulo: string;
  texto: string;
  acao: string;
  ir: () => void;
};

const GERAIS = "GERAIS";
const codigoDoPrefixo = (p: string) => `${p.slice(0, 3)}.${p.slice(3)}`;

/** Administração › Fontes de dados: o que o BPM pode usar do banco (o catálogo). */
export default function FontesDados() {
  const [dados, setDados] = useState<Fontes | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [busca, setBusca] = useState("");
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [tipo, setTipo] = useState<"todos" | ObjetoFonte["objeto"]>("todos");
  const [grupo, setGrupo] = useState<string>("todos");
  const [copias, setCopias] = useState(false);
  const [aberto, setAberto] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const [confirmar, setConfirmar] = useState<ObjetoFonte | null>(null);
  const [atualizando, setAtualizando] = useState(false);
  const [resultado, setResultado] = useState<AtualizacaoFontes | null>(null);
  const [mudados, setMudados] = useState<MudancaFonte[]>([]);
  const [destaque, setDestaque] = useState<string[]>([]);

  const carregar = () => api.fontes().then(setDados).catch((e: Error) => setErro(e.message));
  useEffect(() => {
    carregar();
  }, []);

  // depois de "ir para": rola até o primeiro objeto destacado e apaga o destaque depois
  useEffect(() => {
    if (destaque.length === 0) return;
    const t1 = window.setTimeout(
      () => document.getElementById(`fonte-${destaque[0]}`)?.scrollIntoView({ behavior: "smooth", block: "center" }),
      80,
    );
    const t2 = window.setTimeout(() => setDestaque([]), 3200);
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
    };
  }, [destaque]);

  const objetos = dados?.objetos ?? [];
  const nomeDoGrupo = (g: string) => {
    if (g === GERAIS) return { codigo: "Gerais", nome: "Views, tabelas e funções sem prefixo de processo" };
    const codigo = codigoDoPrefixo(g);
    const p = (dados?.processos ?? []).find((x) => x.codigo === codigo);
    if (p) return { codigo, nome: p.nome };
    if (/O/.test(g.slice(3))) return { codigo, nome: "Atenção: letra O no lugar do zero" };
    return { codigo, nome: "Nenhum processo com este código no BPM" };
  };
  const grupoDe = (o: ObjetoFonte) => o.prefixo ?? GERAIS;

  const passaFiltros = (o: ObjetoFonte, ignorarGrupo = false) => {
    const termo = busca.trim().toLowerCase();
    return (
      (copias || !o.copia) &&
      (tipo === "todos" || o.objeto === tipo) &&
      (filtro === "todos" || (filtro === "habilitados") === o.habilitada) &&
      (ignorarGrupo || grupo === "todos" || grupoDe(o) === grupo) &&
      (!termo || `${o.nome} ${o.descricao}`.toLowerCase().includes(termo))
    );
  };

  const visiveis = objetos.filter((o) => passaFiltros(o));
  const grupos = useMemo(() => {
    const mapa = new Map<string, ObjetoFonte[]>();
    for (const o of visiveis) mapa.set(grupoDe(o), [...(mapa.get(grupoDe(o)) ?? []), o]);
    return [...mapa.entries()].sort(([a], [b]) => (a === GERAIS ? 1 : b === GERAIS ? -1 : a.localeCompare(b)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dados, busca, filtro, tipo, grupo, copias]);

  // a coluna de processos: todos os grupos, com quantos passam nos outros filtros
  const menuGrupos = useMemo(() => {
    const todos = [...new Set(objetos.filter((o) => copias || !o.copia).map(grupoDe))];
    todos.sort((a, b) => (a === GERAIS ? 1 : b === GERAIS ? -1 : a.localeCompare(b)));
    return todos.map((g) => ({ g, n: objetos.filter((o) => grupoDe(o) === g && passaFiltros(o, true)).length }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dados, busca, filtro, tipo, copias]);

  /** Leva até objetos: limpa o que esconderia, escolhe o grupo e destaca (abre se for um só). */
  const irPara = (nomes: string[], abrir = false) => {
    const alvos = objetos.filter((o) => nomes.includes(o.nome));
    if (alvos.length === 0) return;
    setBusca("");
    setFiltro("todos");
    setTipo("todos");
    if (alvos.some((o) => o.copia)) setCopias(true);
    const gs = new Set(alvos.map(grupoDe));
    setGrupo(gs.size === 1 ? [...gs][0] : "todos");
    setDestaque(nomes);
    if (abrir && nomes.length === 1) window.setTimeout(() => setAberto(nomes[0]), 450);
  };

  const problemas: Problema[] = [];
  for (const o of objetos) {
    if (!o.habilitada && o.usado_em.length > 0)
      problemas.push({
        id: `des-${o.nome}`,
        nivel: "erro",
        titulo: `${o.nome} está desabilitada, mas é usada`,
        texto: `${o.usado_em.map((u) => u.codigo).join(", ")} usa este objeto: as listas ficam vazias e as automações dão erro.`,
        acao: "Abrir o objeto",
        ir: () => irPara([o.nome], true),
      });
    if (o.habilitada && o.copia)
      problemas.push({
        id: `cop-${o.nome}`,
        nivel: "aviso",
        titulo: `Cópia habilitada: ${o.nome}`,
        texto: "Cópias de backup e teste não deveriam ser usadas pelos processos.",
        acao: "Abrir o objeto",
        ir: () => irPara([o.nome], true),
      });
  }
  for (const m of mudados)
    problemas.push({
      id: `mud-${m.nome}`,
      nivel: m.usado_em.length > 0 ? "erro" : "aviso",
      titulo: `${m.nome} mudou no banco`,
      texto: m.usado_em.length
        ? `Parâmetros ou colunas mudaram. Confira ${m.usado_em.map((u) => u.codigo).join(", ")} no construtor.`
        : "Parâmetros ou colunas mudaram desde a última leitura.",
      acao: "Abrir o objeto",
      ir: () => irPara([m.nome], true),
    });
  for (const [a, b] of dados?.prefixos_parecidos ?? [])
    problemas.push({
      id: `pre-${a}-${b}`,
      nivel: "aviso",
      titulo: `Prefixos quase iguais: ${a}_ e ${b}_`,
      texto: "Um deles tem a letra O no lugar do zero. Confira qual é o certo antes de habilitar.",
      acao: "Ver os objetos",
      ir: () => irPara(objetos.filter((o) => o.prefixo === a || o.prefixo === b).map((o) => o.nome)),
    });

  const trocar = (o: ObjetoFonte) => {
    setDados((d) => d && { ...d, objetos: d.objetos.map((x) => (x.nome === o.nome ? o : x)) });
  };

  const alterar = async (o: ObjetoFonte, mudanca: { habilitada?: boolean; tipo?: UsoFonte; descricao?: string }, aviso?: string) => {
    setOcupado(o.nome);
    try {
      trocar(await api.alterarFonte(o.nome, mudanca));
      if (aviso) toast.success(aviso);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setOcupado(null);
    }
  };

  const ligarDesligar = (o: ObjetoFonte) => {
    if (o.habilitada && o.usado_em.length > 0) return setConfirmar(o);
    alterar(o, { habilitada: !o.habilitada }, `${o.nome} ${o.habilitada ? "desabilitada" : "habilitada"}.`);
  };

  const atualizar = async () => {
    setAtualizando(true);
    try {
      const r = await api.atualizarFontes();
      setResultado(r);
      setMudados(r.mudancas);
      await carregar();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setAtualizando(false);
    }
  };

  const objetoAberto = objetos.find((o) => o.nome === aberto) ?? null;
  const semCopias = objetos.filter((o) => copias || !o.copia);
  const nCopias = objetos.filter((o) => o.copia).length;
  const resumo = [
    { rotulo: "No banco", valor: semCopias.length, icone: Database, cor: "text-foreground", aoClicar: () => setFiltro("todos") },
    { rotulo: "Habilitados", valor: semCopias.filter((o) => o.habilitada).length, icone: CheckCircle2, cor: "text-emerald-600", aoClicar: () => setFiltro("habilitados") },
    { rotulo: "Desabilitados", valor: semCopias.filter((o) => !o.habilitada).length, icone: CircleOff, cor: "text-zinc-500", aoClicar: () => setFiltro("desabilitados") },
    {
      rotulo: "Precisam de atenção",
      valor: problemas.length,
      icone: TriangleAlert,
      cor: problemas.length ? "text-amber-600" : "text-zinc-400",
      aoClicar: () => document.getElementById("fontes-atencao")?.scrollIntoView({ behavior: "smooth", block: "center" }),
    },
  ];

  return (
    <div className="flex flex-col gap-6">
      <CabecalhoPagina
        titulo="Fontes de dados"
        subtitulo="O que o BPM pode usar do banco. Só o que está habilitado aparece no construtor e roda nos pedidos."
        acoes={
          <div className="flex flex-col items-end gap-1">
            <Button variant="outline" onClick={atualizar} disabled={atualizando}>
              <RefreshCw className={cn("size-4", atualizando && "animate-spin")} /> Atualizar do banco
            </Button>
            <span className="text-xs text-muted-foreground">
              {dados?.lido_em ? `Lido em ${formatoData.format(new Date(dados.lido_em))}` : "Ainda não relido"}
            </span>
          </div>
        }
      />

      {erro && <p className="aviso-erro">{erro}</p>}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {resumo.map((r) => (
          <button
            key={r.rotulo}
            type="button"
            onClick={r.aoClicar}
            className="group flex items-center gap-3 rounded-xl border border-border bg-card px-4 py-3 text-left shadow-xs transition-all hover:-translate-y-0.5 hover:border-zinc-300 hover:shadow-md"
          >
            <span className={cn("flex size-9 items-center justify-center rounded-lg bg-muted", r.cor)}>
              <r.icone className="size-[18px]" />
            </span>
            <span className="flex flex-col">
              <span className="text-2xl leading-none font-semibold tabular-nums">{dados ? r.valor : "–"}</span>
              <span className="text-xs text-muted-foreground">{r.rotulo}</span>
            </span>
          </button>
        ))}
      </div>

      {problemas.length > 0 && (
        <Card id="fontes-atencao" className="gap-0 overflow-hidden p-0">
          <div className="flex items-center gap-2 border-b border-border bg-amber-50/60 px-5 py-3">
            <TriangleAlert className="size-4 text-amber-600" />
            <h2 className="text-sm font-semibold">Precisa de atenção</h2>
            <span className="rounded-full bg-amber-100 px-2 text-xs font-semibold text-amber-800">{problemas.length}</span>
          </div>
          <ul className="divide-y divide-border">
            {problemas.map((p) => (
              <li key={p.id}>
                <button
                  type="button"
                  onClick={p.ir}
                  className="group flex w-full items-center gap-3 px-5 py-3 text-left transition-colors hover:bg-secondary/60"
                >
                  <span className={cn("size-2 shrink-0 rounded-full", p.nivel === "erro" ? "bg-red-500" : "bg-amber-500")} />
                  <span className="flex min-w-0 flex-1 flex-col">
                    <span className="truncate text-sm font-medium">{p.titulo}</span>
                    <span className="truncate text-xs text-muted-foreground">{p.texto}</span>
                  </span>
                  <span className="flex shrink-0 items-center gap-1 text-xs font-semibold text-marca opacity-70 transition-opacity group-hover:opacity-100">
                    {p.acao} <ArrowRight className="size-3.5 transition-transform group-hover:translate-x-0.5" />
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <div className="grid items-start gap-6 lg:grid-cols-[240px_1fr]">
        <Card className="gap-0 p-2 lg:sticky lg:top-4">
          <span className="px-3 pt-2 pb-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">Processos</span>
          <nav aria-label="Processos" className="flex flex-col gap-0.5">
            {[{ g: "todos", n: objetos.filter((o) => passaFiltros(o, true)).length }, ...menuGrupos].map(({ g, n }) => {
              const ativo = grupo === g;
              const info = g === "todos" ? { codigo: "Todos", nome: "" } : nomeDoGrupo(g);
              return (
                <button
                  key={g}
                  type="button"
                  onClick={() => setGrupo(g)}
                  className={cn(
                    "relative flex items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors",
                    ativo ? "text-marca" : "text-foreground hover:bg-muted",
                  )}
                >
                  {ativo && (
                    <motion.span layoutId="fontes-grupo" className="absolute inset-0 rounded-lg bg-primary/10" transition={{ type: "spring", stiffness: 400, damping: 34 }} />
                  )}
                  <span className="relative flex min-w-0 flex-1 flex-col">
                    <span className="font-semibold">{info.codigo}</span>
                    {info.nome && <span className="truncate text-[11px] text-muted-foreground">{info.nome}</span>}
                  </span>
                  <span className="relative text-xs text-muted-foreground tabular-nums">{n}</span>
                </button>
              );
            })}
          </nav>
        </Card>

        <div className="flex min-w-0 flex-col gap-4">
          <Card className="flex-row flex-wrap items-center gap-3 p-3">
            <div className="relative min-w-56 flex-1">
              <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input aria-label="Buscar" placeholder="Buscar por nome ou descrição" className="pl-9" value={busca} onChange={(e) => setBusca(e.target.value)} />
            </div>
            <Segmentado<Filtro>
              rotulo="Situação"
              valor={filtro}
              aoMudar={setFiltro}
              opcoes={[
                { valor: "todos", rotulo: "Todos" },
                { valor: "habilitados", rotulo: "Habilitados" },
                { valor: "desabilitados", rotulo: "Desabilitados" },
              ]}
            />
            <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Tipo de objeto">
              {(["todos", "proc", "view", "tabela", "funcao"] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  aria-pressed={tipo === t}
                  onClick={() => setTipo(t)}
                  className={cn(
                    "rounded-full px-3 py-1 text-xs font-semibold ring-1 transition-colors",
                    tipo === t ? "bg-foreground text-background ring-foreground" : "bg-card text-muted-foreground ring-border hover:text-foreground hover:ring-zinc-300",
                  )}
                >
                  {t === "todos" ? "Todos os tipos" : OBJETO[t]}
                </button>
              ))}
            </div>
            {nCopias > 0 && (
              <Label className="flex cursor-pointer items-center gap-2 text-xs font-normal text-muted-foreground">
                <Checkbox checked={copias} onCheckedChange={(v) => setCopias(v === true)} />
                Mostrar cópias ({nCopias})
              </Label>
            )}
          </Card>

          {dados === null && !erro && (
            <Card className="gap-3 p-5">
              {Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-4" style={{ width: `${40 + ((i * 13) % 45)}%` }} />)}
            </Card>
          )}
          {dados !== null && visiveis.length === 0 && <Vazio icone={Database} titulo="Nada encontrado">Mude a busca ou os filtros.</Vazio>}

          {grupos.map(([g, itens]) => {
            const info = nomeDoGrupo(g);
            const ligados = itens.filter((o) => o.habilitada).length;
            return (
              <Card key={g} className="gap-0 overflow-hidden p-0">
                <div className="flex flex-wrap items-center gap-3 border-b border-border bg-muted/40 px-5 py-3">
                  <span className="rounded-md bg-primary/10 px-2 py-0.5 text-xs font-bold text-marca">{info.codigo}</span>
                  <span className="min-w-0 flex-1 truncate text-sm font-semibold">{info.nome}</span>
                  <span className="text-xs text-muted-foreground">
                    {itens.length} {itens.length === 1 ? "objeto" : "objetos"} · {ligados} habilitado{ligados === 1 ? "" : "s"}
                  </span>
                </div>
                <ul className="divide-y divide-border/70">
                  {itens.map((o) => {
                    const realce = destaque.includes(o.nome);
                    return (
                      <li
                        key={o.nome}
                        id={`fonte-${o.nome}`}
                        role="button"
                        tabIndex={0}
                        onClick={() => setAberto(o.nome)}
                        onKeyDown={(e) => e.key === "Enter" && setAberto(o.nome)}
                        className={cn(
                          "group grid cursor-pointer grid-cols-[auto_1fr_auto] items-center gap-4 px-5 py-3 transition-all outline-none hover:bg-secondary/60 focus-visible:bg-secondary/60",
                          realce && "bg-amber-50 ring-2 ring-amber-300 ring-inset",
                        )}
                      >
                        <Chave ligada={o.habilitada} ocupada={ocupado === o.nome} rotulo={`Habilitar ${o.nome}`} aoMudar={() => ligarDesligar(o)} />
                        <div className={cn("flex min-w-0 flex-col gap-0.5", !o.habilitada && "opacity-60")}>
                          <span className="flex min-w-0 items-center gap-2">
                            <code className="truncate font-mono text-[13px] font-semibold">{o.nome}</code>
                            {o.copia && <span className="rounded bg-zinc-100 px-1.5 py-px text-[10px] font-semibold text-zinc-600 ring-1 ring-zinc-200">Cópia</span>}
                          </span>
                          <span className="truncate text-xs text-muted-foreground">{o.descricao}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="hidden w-14 text-right text-[11px] font-medium text-muted-foreground sm:inline">{OBJETO[o.objeto]}</span>
                          <SeloUso uso={o.tipo} />
                          <ChevronRight className="size-4 text-muted-foreground opacity-0 transition-all group-hover:translate-x-0.5 group-hover:opacity-100" />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </Card>
            );
          })}
        </div>
      </div>

      <Dialog open={objetoAberto !== null} onOpenChange={(v) => !v && setAberto(null)}>
        {objetoAberto && (
          <Detalhe
            key={objetoAberto.nome}
            o={objetoAberto}
            ocupado={ocupado === objetoAberto.nome}
            aoLigar={() => ligarDesligar(objetoAberto)}
            aoAlterar={(m, aviso) => alterar(objetoAberto, m, aviso)}
          />
        )}
      </Dialog>

      <Dialog open={confirmar !== null} onOpenChange={(v) => !v && setConfirmar(null)}>
        {confirmar && (
          <DialogContent titulo={`Desabilitar ${confirmar.nome}?`} descricao="Estes processos usam este objeto:">
            <ul className="flex flex-col gap-1">
              {confirmar.usado_em.map((u) => (
                <li key={u.codigo} className="text-sm"><span className="font-semibold">{u.codigo}</span> · {u.nome}</li>
              ))}
            </ul>
            <p className="text-sm text-muted-foreground">
              Enquanto estiver desabilitado, o construtor acusa o objeto ao publicar, as listas desses formulários ficam vazias e as
              automações dão erro. Dá para habilitar de novo a qualquer momento.
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="outline" onClick={() => setConfirmar(null)}>Cancelar</Button>
              <Button
                variant="destructive"
                onClick={() => {
                  const o = confirmar;
                  setConfirmar(null);
                  alterar(o, { habilitada: false }, `${o.nome} desabilitada.`);
                }}
              >
                Desabilitar
              </Button>
            </div>
          </DialogContent>
        )}
      </Dialog>

      <Dialog open={resultado !== null} onOpenChange={(v) => !v && setResultado(null)}>
        {resultado && (
          <DialogContent
            titulo="Atualizado do banco"
            descricao={`${resultado.lidos} objetos relidos em ${formatoData.format(new Date(resultado.lido_em))}.`}
            className="max-w-xl"
          >
            {resultado.mudancas.length === 0 ? (
              <p className="flex items-center gap-2 text-sm text-emerald-700">
                <CheckCircle2 className="size-4" /> Nenhum parâmetro nem coluna mudou desde a última leitura.
              </p>
            ) : (
              <ul className="flex flex-col gap-3">
                {resultado.mudancas.map((m) => (
                  <li key={m.nome} className="flex flex-col gap-1.5 rounded-lg bg-amber-50 p-3 ring-1 ring-amber-200">
                    <button
                      type="button"
                      className="flex items-center gap-1 text-left font-mono text-sm font-semibold hover:text-marca"
                      onClick={() => {
                        setResultado(null);
                        irPara([m.nome], true);
                      }}
                    >
                      {m.nome} <ArrowRight className="size-3.5" />
                    </button>
                    <span className="text-xs">Parâmetros: {m.parametros_antes.join(", ") || "nenhum"} → {m.parametros_depois.join(", ") || "nenhum"}</span>
                    <span className="text-xs">Colunas: {m.colunas_antes.join(", ") || "nenhuma"} → {m.colunas_depois.join(", ") || "nenhuma"}</span>
                    {m.usado_em.length > 0 && (
                      <span className="text-xs">
                        Confira no construtor:{" "}
                        {m.usado_em.map((u, i) => (
                          <span key={u.codigo}>
                            {i > 0 && ", "}
                            <Link className="font-semibold text-marca hover:underline" to={`/admin/construtor/${encodeURIComponent(u.codigo)}`}>{u.codigo}</Link>
                          </span>
                        ))}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            )}
            <div className="flex justify-end">
              <Button onClick={() => setResultado(null)}>Fechar</Button>
            </div>
          </DialogContent>
        )}
      </Dialog>
    </div>
  );
}

function Detalhe({ o, ocupado, aoLigar, aoAlterar }: {
  o: ObjetoFonte;
  ocupado: boolean;
  aoLigar: () => void;
  aoAlterar: (m: { tipo?: UsoFonte; descricao?: string }, aviso?: string) => void;
}) {
  const [descricao, setDescricao] = useState(o.descricao);
  const [valores, setValores] = useState<Record<string, string>>({});
  const [teste, setTeste] = useState<TesteFonte | null>(null);
  const [testando, setTestando] = useState(false);
  const podeTestar = o.tipo === "lista" || o.tipo === "consulta";

  const testar = async () => {
    setTestando(true);
    try {
      setTeste(await api.testarFonte(o.nome, valores));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setTestando(false);
    }
  };

  return (
    <SheetContent titulo={<code className="font-mono text-lg break-all">{o.nome}</code>} className="max-w-xl">
      <div className="flex items-center justify-between gap-3 rounded-xl bg-muted/50 px-4 py-3">
        <span className="flex flex-col">
          <span className="text-sm font-semibold">{o.habilitada ? "Habilitada" : "Desabilitada"}</span>
          <span className="text-xs text-muted-foreground">
            {o.habilitada ? "Pode ser usada no construtor e nos pedidos." : "O construtor não a encontra e os pedidos não a executam."}
          </span>
        </span>
        <Chave ligada={o.habilitada} ocupada={ocupado} rotulo={`Habilitar ${o.nome}`} aoMudar={aoLigar} />
      </div>

      <div className="flex flex-col gap-1.5">
        <Titulo>Para que serve</Titulo>
        <Select value={o.tipo} onValueChange={(v) => aoAlterar({ tipo: v as UsoFonte }, "Uso alterado.")}>
          <SelectTrigger aria-label="Para que serve" disabled={o.usos.length < 2}>
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {o.usos.map((u) => (
              <SelectItem key={u} value={u}>{USO[u].rotulo} · {USO[u].ajuda}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        {o.usos.length < 2 && <span className="text-xs text-muted-foreground">{OBJETO[o.objeto]} só é lida: serve só como lista.</span>}
      </div>

      <div className="flex flex-col gap-1.5">
        <Titulo>Descrição</Titulo>
        <Textarea
          value={descricao}
          maxLength={300}
          rows={2}
          onChange={(e) => setDescricao(e.target.value)}
          onBlur={() => descricao.trim() !== o.descricao && aoAlterar({ descricao }, "Descrição salva.")}
        />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div className="flex flex-col gap-1.5">
          <Titulo>Parâmetros (IN)</Titulo>
          <Lista itens={o.parametros} vazio="Nenhum" />
        </div>
        <div className="flex flex-col gap-1.5">
          <Titulo>Colunas devolvidas (OUT)</Titulo>
          <Lista itens={o.colunas} vazio="Nenhuma" />
        </div>
      </div>

      <div className="flex flex-col gap-1.5">
        <Titulo>Usado em</Titulo>
        {o.usado_em.length === 0 ? (
          <span className="text-sm text-muted-foreground">Nenhum processo usa.</span>
        ) : (
          <div className="flex flex-wrap gap-2">
            {o.usado_em.map((u) => (
              <Link
                key={u.codigo}
                to={`/admin/construtor/${encodeURIComponent(u.codigo)}`}
                className="rounded-lg bg-primary/10 px-2 py-1 text-xs font-semibold text-marca transition-colors hover:bg-primary/20"
              >
                {u.codigo} · {u.nome}
              </Link>
            ))}
          </div>
        )}
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-border p-4">
        <span className="flex items-center gap-2 text-sm font-semibold"><FlaskConical className="size-4 text-marca" /> Testar</span>
        {podeTestar ? (
          <>
            {o.parametros.map((p) => (
              <label key={p} className="flex items-center gap-3 text-sm">
                <code className="w-36 shrink-0 truncate font-mono text-xs">{p}</code>
                <Input className="h-8" value={valores[p] ?? ""} onChange={(e) => setValores({ ...valores, [p]: e.target.value })} />
              </label>
            ))}
            <Button size="sm" className="w-fit" onClick={testar} disabled={testando}>
              {testando ? <Loader2 className="size-4 animate-spin" /> : <Play className="size-4" />} Executar teste
            </Button>
            {teste && (
              <div className="flex flex-col gap-2">
                <span className={cn("flex items-center gap-1.5 text-xs font-semibold", teste.ok ? "text-emerald-700" : "text-red-700")}>
                  {teste.ok ? <CheckCircle2 className="size-3.5" /> : <AlertTriangle className="size-3.5" />}
                  {teste.ok ? `${teste.linhas.length} linha(s) em ${teste.duracao_ms} ms` : "Erro"}
                </span>
                {teste.erro && <p className="rounded-lg bg-red-50 px-3 py-2 font-mono text-xs text-red-700 ring-1 ring-red-200">{teste.erro}</p>}
                {teste.linhas.length > 0 && (
                  <div className="max-h-72 overflow-auto rounded-lg border border-border">
                    <table className="w-full text-xs">
                      <thead className="sticky top-0 bg-muted">
                        <tr>{teste.colunas.map((c) => <th key={c} className="px-2 py-1.5 text-left font-semibold">{c}</th>)}</tr>
                      </thead>
                      <tbody>
                        {teste.linhas.map((l, i) => (
                          <tr key={i} className="border-t border-border/70">
                            {teste.colunas.map((c) => (
                              <td key={c} className="max-w-48 truncate px-2 py-1">
                                {typeof l[c] === "object" && l[c] !== null ? JSON.stringify(l[c]) : String(l[c] ?? "")}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            )}
          </>
        ) : (
          <p className="text-sm text-muted-foreground">
            {o.tipo === "acao"
              ? "Esta procedure grava dados, por isso não é testada aqui. Ela roda na Automação do fluxo; num pedido de teste, o histórico mostra com quais parâmetros ela seria chamada."
              : "Responsável é testado no pedido de teste, ao cair a etapa."}
          </p>
        )}
      </div>

      {o.alterado_por && o.alterado_em && (
        <span className="text-xs text-muted-foreground">Alterado por {o.alterado_por} em {formatoData.format(new Date(o.alterado_em))}</span>
      )}
    </SheetContent>
  );
}
