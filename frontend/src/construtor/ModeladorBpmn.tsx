/*
 * Modelador de processos em BPMN 2.0 (bpmn-js), no estilo do modelador da plataforma antiga:
 * paleta de formas com nomes à esquerda, Pool com raias no centro (os atalhos aparecem ao lado
 * do elemento) e propriedades à direita. O desenho vira as etapas e setas que o motor executa.
 */
import BpmnModeler from "bpmn-js/lib/Modeler";
import "bpmn-js/dist/assets/diagram-js.css";
import "bpmn-js/dist/assets/bpmn-js.css";
import "bpmn-js/dist/assets/bpmn-font/css/bpmn-embedded.css";
import {
  ArrowRight,
  CheckCircle2,
  Circle,
  CircleDot,
  Cog,
  Diamond,
  Hand,
  Maximize2,
  Rows3,
  SquareUser,
  Undo2,
  Redo2,
  ZoomIn,
  ZoomOut,
  Pencil,
  Plus,
  Users,
  type LucideIcon,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState, type MouseEvent as ReactMouseEvent } from "react";
import type { Campo, Funcao, ProcedureCatalogo, Processo, Responsavel, TipoEtapa, TipoResponsavel, UsuarioAdmin } from "@/api";
import { DialogoFuncao } from "@/components/DialogoFuncao";
import { Avatar, Input, Label } from "@/components/ui/basicos";
import { Segmentado } from "@/components/ui/escolhas";
import { Dica, Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/sobreposicoes";
import { cn } from "@/lib/utils";
import { converter, ehHumano, ehNo, idEtapa, raiaDoElemento, type Elemento } from "./bpmnParaDefinicao";
import { LigacaoParametros } from "./LigacaoParametros";
import { ligarParametros, todosCampos } from "./util";

// ---------------- paleta ----------------

type ItemPaleta = { id: string; rotulo: string; icone: LucideIcon; tipo?: string; etapa?: TipoEtapa; acao?: "pool" | "raia" | "seta" | "mao" };
const GRUPOS: { titulo: string; itens: ItemPaleta[] }[] = [
  {
    titulo: "Quem faz",
    itens: [
      { id: "pool", rotulo: "Pool (processo)", icone: Rows3, acao: "pool" },
      { id: "raia", rotulo: "Função", icone: Users, acao: "raia" },
    ],
  },
  {
    titulo: "Eventos",
    itens: [
      { id: "inicio", rotulo: "Início", icone: Circle, tipo: "bpmn:StartEvent" },
      { id: "fim", rotulo: "Fim", icone: CircleDot, tipo: "bpmn:EndEvent" },
    ],
  },
  {
    titulo: "Atividades",
    itens: [
      { id: "tarefa", rotulo: "Tarefa", icone: SquareUser, tipo: "bpmn:UserTask", etapa: "tarefa" },
      { id: "aprovacao", rotulo: "Aprovação", icone: CheckCircle2, tipo: "bpmn:UserTask", etapa: "aprovacao" },
      { id: "automacao", rotulo: "Automação", icone: Cog, tipo: "bpmn:ServiceTask", etapa: "automacao" },
    ],
  },
  {
    titulo: "Decisões",
    itens: [{ id: "decisao", rotulo: "Decisão (Sim/Não)", icone: Diamond, tipo: "bpmn:ExclusiveGateway" }],
  },
  {
    titulo: "Conexões",
    itens: [
      { id: "seta", rotulo: "Seta", icone: ArrowRight, acao: "seta" },
      { id: "mao", rotulo: "Mover o quadro", icone: Hand, acao: "mao" },
    ],
  },
];

const OPERADORES = [
  { op: "=", rotulo: "é igual a" },
  { op: "!=", rotulo: "é diferente de" },
  { op: ">", rotulo: "é maior que" },
  { op: "<", rotulo: "é menor que" },
  { op: "preenchido", rotulo: "está preenchido" },
  { op: "vazio", rotulo: "está vazio" },
];

/** Quem faz, além das funções cadastradas: papéis que dependem do pedido e opções técnicas. */
const DO_PEDIDO: { valor: TipoResponsavel; rotulo: string }[] = [
  { valor: "solicitante", rotulo: "Quem abriu o pedido" },
  { valor: "gerente_loja", rotulo: "Gerente da loja do pedido" },
];
const AVANCADO: { valor: TipoResponsavel; rotulo: string }[] = [
  { valor: "grupo", rotulo: "Grupo do AD" },
  { valor: "procedure", rotulo: "Procedure define" },
];
const NOVA_FUNCAO = "__nova__";

interface Props {
  processo: Processo;
  catalogo: ProcedureCatalogo[];
  usuarios: UsuarioAdmin[];
  funcoes: Funcao[];
  aoMudarFuncoes: () => void;
  idsComProblema: Set<string>;
  aoMudar: (p: Processo) => void;
}

export default function ModeladorBpmn({ processo, catalogo, usuarios, funcoes, aoMudarFuncoes, idsComProblema, aoMudar }: Props) {
  const [dialogoFuncao, setDialogoFuncao] = useState<{ funcao: Funcao | null; raia: string | null } | null>(null);
  const quadro = useRef<HTMLDivElement>(null);
  const modeler = useRef<BpmnModeler | null>(null);
  const processoRef = useRef(processo);
  processoRef.current = processo;
  const tiposNovos = useRef<Record<string, TipoEtapa>>({});
  const [selecionado, setSelecionado] = useState<Elemento | null>(null);
  const [versaoSel, setVersaoSel] = useState(0); // força redesenho do painel quando o elemento muda

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const servico = <T = any,>(nome: string): T => modeler.current!.get(nome) as T;

  /** Lê o desenho e atualiza etapas, setas, raias e o XML do processo. */
  const sincronizar = useCallback(async (mudanca?: Partial<Processo>) => {
    const m = modeler.current;
    if (!m) return;
    const base = { ...processoRef.current, ...mudanca };
    const elementos = servico<{ getAll: () => Elemento[] }>("elementRegistry").getAll();
    const { xml } = await m.saveXML({ format: false });
    const novo: Processo = { ...base, ...converter(elementos, base, tiposNovos.current), bpmn: xml ?? base.bpmn };
    processoRef.current = novo;
    aoMudar(novo);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [aoMudar]);

  // ---------- cria o modelador uma vez por processo ----------
  useEffect(() => {
    const m = new BpmnModeler({ container: quadro.current! });
    modeler.current = m;
    let vivo = true;
    let espera: number | undefined;

    m.importXML(processoRef.current.bpmn ?? "").then(() => {
      if (!vivo) return;
      servico("canvas").zoom("fit-viewport", "auto");
    }).catch(() => undefined);

    m.on("commandStack.changed", () => {
      window.clearTimeout(espera);
      espera = window.setTimeout(() => void sincronizar(), 250);
    });
    m.on("selection.changed", (e: { newSelection: Elemento[] }) => {
      setSelecionado(e.newSelection[0] ?? null);
      setVersaoSel((v) => v + 1);
    });
    m.on("element.changed", (e: { element: Elemento }) => {
      setSelecionado((s: Elemento | null) => (s && s.id === e.element.id ? e.element : s));
      setVersaoSel((v) => v + 1);
    });
    return () => {
      vivo = false;
      window.clearTimeout(espera);
      m.destroy();
      modeler.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [processo.codigo]);

  // ---------- destaca no desenho o que a verificação apontou ----------
  useEffect(() => {
    const m = modeler.current;
    if (!m) return;
    const canvas = servico("canvas");
    for (const el of servico<{ getAll: () => Elemento[] }>("elementRegistry").getAll()) {
      if (!ehNo(el)) continue;
      if (idsComProblema.has(idEtapa(el.id))) canvas.addMarker(el.id, "com-problema");
      else canvas.removeMarker(el.id, "com-problema");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [idsComProblema, processo.bpmn]);

  // ---------- paleta ----------
  const usarItem = (item: ItemPaleta, evento: ReactMouseEvent) => {
    const m = modeler.current;
    if (!m) return;
    const ev = evento.nativeEvent;
    if (item.acao === "seta") return servico("globalConnect").start(ev);
    if (item.acao === "mao") return servico("handTool").activateHand(ev);
    if (item.acao === "raia") {
      const pool = servico<{ getAll: () => Elemento[] }>("elementRegistry").getAll().find((e) => e.type === "bpmn:Participant");
      if (pool) servico("modeling").addLane(pool, "bottom");
      return;
    }
    const fabrica = servico("elementFactory");
    const forma = item.acao === "pool"
      ? fabrica.createParticipantShape()
      : fabrica.createShape({ type: item.tipo });
    if (item.etapa) {
      tiposNovos.current[forma.id] = item.etapa;
      forma.businessObject.name = item.rotulo;
    }
    servico("create").start(ev, forma);
  };

  /** A raia passa a ser a função: ganha o nome dela e as atividades vão para os membros. */
  const aplicarFuncao = (raiaId: string, f: Funcao) => {
    const lane = servico("elementRegistry").get(raiaId);
    if (!lane) return;
    if ((lane.businessObject.name ?? "") !== f.nome) servico("modeling").updateLabel(lane, f.nome);
    const resp: Responsavel = { descricao: f.nome, tipo: "funcao", funcao: f.id };
    const atuais = processoRef.current.raias;
    const raias = atuais.some((r) => r.id === raiaId)
      ? atuais.map((r) => (r.id === raiaId ? { ...r, nome: f.nome, responsavel: resp } : r))
      : [...atuais, { id: raiaId, nome: f.nome, responsavel: resp }];
    void sincronizar({ raias });
  };

  const acaoQuadro = (acao: "mais" | "menos" | "ajustar" | "desfazer" | "refazer") => {
    const canvas = servico("canvas");
    if (acao === "ajustar") canvas.zoom("fit-viewport", "auto");
    else if (acao === "mais") canvas.zoom(canvas.zoom() * 1.2);
    else if (acao === "menos") canvas.zoom(canvas.zoom() / 1.2);
    else if (acao === "desfazer") servico("commandStack").undo();
    else servico("commandStack").redo();
  };

  return (
    <div className="grid h-[680px] grid-cols-[196px_minmax(0,1fr)_320px] overflow-hidden rounded-xl border border-border bg-card shadow-xs max-lg:grid-cols-1 max-lg:h-auto">
      {/* ---------- paleta ---------- */}
      <aside className="flex flex-col gap-3 overflow-y-auto border-r border-border bg-muted/40 p-3 max-lg:border-r-0 max-lg:border-b" aria-label="Formas">
        <span className="px-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">Formas</span>
        {GRUPOS.map((g) => (
          <div key={g.titulo} className="flex flex-col gap-0.5">
            <span className="px-1 pb-1 text-[11px] font-medium text-muted-foreground">{g.titulo}</span>
            {g.itens.map((item) => (
              <button
                key={item.id}
                type="button"
                onMouseDown={(e) => !item.acao || item.acao === "pool" ? usarItem(item, e) : undefined}
                onClick={(e) => item.acao && item.acao !== "pool" ? usarItem(item, e) : undefined}
                className="group flex items-center gap-2.5 rounded-lg px-2 py-1.5 text-left text-[13px] text-foreground/80 transition-all hover:bg-card hover:text-foreground hover:shadow-sm active:scale-[0.98]"
              >
                <span className="flex size-7 items-center justify-center rounded-md border border-border bg-card text-muted-foreground transition-colors group-hover:border-primary/40 group-hover:text-primary">
                  <item.icone className="size-4" strokeWidth={1.75} />
                </span>
                {item.rotulo}
              </button>
            ))}
          </div>
        ))}
        <p className="mt-auto px-1 text-[11px] leading-relaxed text-muted-foreground">
          Arraste uma forma para o quadro. Ao clicar num elemento, os atalhos ao lado criam o próximo passo.
        </p>
      </aside>

      {/* ---------- quadro ---------- */}
      <div className="relative min-h-[520px] bg-[radial-gradient(circle,#e4e4e7_1px,transparent_1px)] [background-size:18px_18px]">
        <div ref={quadro} className="modelador-bpmn absolute inset-0" />
        <div className="absolute bottom-3 left-3 flex gap-1 rounded-lg border border-border bg-card p-1 shadow-sm">
          {([
            ["desfazer", Undo2, "Desfazer (Ctrl+Z)"], ["refazer", Redo2, "Refazer (Ctrl+Y)"],
            ["menos", ZoomOut, "Diminuir"], ["mais", ZoomIn, "Aumentar"], ["ajustar", Maximize2, "Ajustar à tela"],
          ] as const).map(([acao, Icone, dica]) => (
            <Dica key={acao} texto={dica} lado="top">
              <button type="button" onClick={() => acaoQuadro(acao)} aria-label={dica}
                className="flex size-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground">
                <Icone className="size-4" />
              </button>
            </Dica>
          ))}
        </div>
      </div>

      {/* ---------- propriedades ---------- */}
      <aside className="flex flex-col overflow-y-auto border-l border-border max-lg:border-l-0 max-lg:border-t" aria-label="Propriedades">
        <div className="border-b border-border px-4 py-3">
          <span className="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">Propriedades</span>
        </div>
        <div className="p-4">
          {selecionado && modeler.current ? (
            <PainelPropriedades
              key={`${selecionado.id}-${versaoSel}`}
              elemento={selecionado}
              processo={processo}
              catalogo={catalogo}
              usuarios={usuarios}
              funcoes={funcoes}
              servico={servico}
              tiposNovos={tiposNovos.current}
              sincronizar={sincronizar}
              aoEscolherFuncao={aplicarFuncao}
              aoAbrirFuncao={(funcao, raia) => setDialogoFuncao({ funcao, raia })}
            />
          ) : (
            <p className="text-sm text-muted-foreground">Clique num elemento do desenho para ver e editar as propriedades.</p>
          )}
        </div>
      </aside>

      <DialogoFuncao
        aberto={dialogoFuncao !== null}
        funcao={dialogoFuncao?.funcao}
        usuarios={usuarios}
        aoFechar={() => setDialogoFuncao(null)}
        aoSalvar={(f) => {
          if (dialogoFuncao?.raia) aplicarFuncao(dialogoFuncao.raia, f);
          setDialogoFuncao(null);
          aoMudarFuncoes();
        }}
      />
    </div>
  );
}

// ---------------- painel de propriedades ----------------

function Campo_({ rotulo, children }: { rotulo: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label className="text-xs text-muted-foreground">{rotulo}</Label>
      {children}
    </div>
  );
}

function PainelPropriedades({ elemento, processo, catalogo, usuarios, funcoes, servico, tiposNovos, sincronizar, aoEscolherFuncao, aoAbrirFuncao }: {
  elemento: Elemento;
  processo: Processo;
  catalogo: ProcedureCatalogo[];
  usuarios: UsuarioAdmin[];
  funcoes: Funcao[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  servico: (nome: string) => any;
  tiposNovos: Record<string, TipoEtapa>;
  sincronizar: (m?: Partial<Processo>) => Promise<void>;
  aoEscolherFuncao: (raia: string, f: Funcao) => void;
  aoAbrirFuncao: (f: Funcao | null, raia: string | null) => void;
}) {
  const bo = elemento.businessObject;
  const [nome, setNome] = useState<string>(bo.name ?? "");
  const campos: Campo[] = todosCampos(processo).filter((c) => c.tipo !== "informativo");
  const etapa = processo.etapas.find((e) => e.id === idEtapa(elemento.id));

  const salvarNome = () => {
    if ((bo.name ?? "") !== nome) servico("modeling").updateLabel(elemento, nome);
  };
  const mudarEtapa = (m: Partial<NonNullable<typeof etapa>>) =>
    void sincronizar({ etapas: processo.etapas.map((e) => (e.id === idEtapa(elemento.id) ? { ...e, ...m } : e)) });

  const campoNome = (rotulo: string) => (
    <Campo_ rotulo={rotulo}>
      <Input value={nome} onChange={(e) => setNome(e.target.value)} onBlur={salvarNome}
        onKeyDown={(e) => e.key === "Enter" && salvarNome()} />
    </Campo_>
  );

  const tipoTexto: Record<string, string> = {
    "bpmn:Participant": "Pool", "bpmn:Lane": "Função", "bpmn:StartEvent": "Início", "bpmn:EndEvent": "Fim",
    "bpmn:UserTask": "Atividade humana", "bpmn:Task": "Atividade humana", "bpmn:ServiceTask": "Automação",
    "bpmn:ExclusiveGateway": "Decisão", "bpmn:SequenceFlow": "Seta",
  };

  const cabecalho = (
    <div className="mb-4 flex items-center gap-2">
      <span className="rounded-md bg-secondary px-2 py-0.5 text-[11px] font-semibold text-secondary-foreground">
        {tipoTexto[elemento.type] ?? elemento.type.replace("bpmn:", "")}
      </span>
      {etapa && <code className="truncate text-[11px] text-muted-foreground">{etapa.id}</code>}
    </div>
  );

  // ---- função (raia do BPMN): quem faz ----
  if (elemento.type === "bpmn:Lane") {
    const raia = processo.raias.find((r) => r.id === elemento.id);
    const resp: Responsavel = raia?.responsavel ?? { descricao: bo.name ?? "Função" };
    const tipo = resp.tipo ?? (resp.funcao ? "funcao" : resp.procedure ? "procedure" : resp.grupo ? "grupo" : undefined);
    const mudarResp = (m: Partial<Responsavel>) => {
      const novoResp: Responsavel = { ...resp, descricao: bo.name ?? "Função", ...m };
      const raias = processo.raias.some((r) => r.id === elemento.id)
        ? processo.raias.map((r) => (r.id === elemento.id ? { ...r, responsavel: novoResp } : r))
        : [...processo.raias, { id: elemento.id, nome: bo.name ?? "Função", responsavel: novoResp }];
      void sincronizar({ raias });
    };
    const camposLoja = campos.filter((c) => c.tipo === "lista");
    const procsResp = catalogo.filter((p) => p.tipo === "responsavel");
    const proc = catalogo.find((p) => p.nome === resp.procedure);
    const funcao = tipo === "funcao" ? funcoes.find((f) => f.id === resp.funcao) : undefined;
    const valor = tipo === "funcao" ? `f:${resp.funcao}` : (tipo ?? "");
    const nomePessoa = (login: string) => usuarios.find((u) => u.login === login)?.nome ?? login;
    const escolher = (v: string) => {
      if (v === NOVA_FUNCAO) return aoAbrirFuncao(null, elemento.id);
      if (v.startsWith("f:")) {
        const f = funcoes.find((x) => x.id === v.slice(2));
        if (f) aoEscolherFuncao(elemento.id, f);
        return;
      }
      mudarResp({ tipo: v as TipoResponsavel, funcao: null });
    };
    const rotuloGrupo = "px-2 pt-2 pb-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase";
    return (
      <div className="flex flex-col gap-4">
        {cabecalho}
        <Campo_ rotulo="Quem faz as atividades">
          <Select value={valor} onValueChange={escolher}>
            <SelectTrigger><SelectValue placeholder="Escolha a função…" /></SelectTrigger>
            <SelectContent>
              <SelectGroup>
                <div className={rotuloGrupo}>Funções</div>
                {funcoes.map((f) => <SelectItem key={f.id} value={`f:${f.id}`}>{f.nome}</SelectItem>)}
                <SelectItem value={NOVA_FUNCAO} className="text-primary">
                  <span className="inline-flex items-center gap-1.5"><Plus className="size-3.5" /> Criar nova função…</span>
                </SelectItem>
              </SelectGroup>
              <SelectGroup>
                <div className={rotuloGrupo}>Do pedido</div>
                {DO_PEDIDO.map((q) => <SelectItem key={q.valor} value={q.valor}>{q.rotulo}</SelectItem>)}
              </SelectGroup>
              <SelectGroup>
                <div className={rotuloGrupo}>Avançado</div>
                {AVANCADO.map((q) => <SelectItem key={q.valor} value={q.valor}>{q.rotulo}</SelectItem>)}
              </SelectGroup>
            </SelectContent>
          </Select>
        </Campo_>
        {tipo === "funcao" && !funcao && (
          <p className="text-xs text-destructive">A função escolhida foi apagada. Escolha outra.</p>
        )}
        {funcao && (
          <div className="flex flex-col gap-2 rounded-lg border border-border p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-muted-foreground">
                {funcao.membros.length} pessoa{funcao.membros.length === 1 ? "" : "s"}
              </span>
              <button type="button" onClick={() => aoAbrirFuncao(funcao, null)}
                className="flex items-center gap-1 text-xs text-primary transition-opacity hover:opacity-80">
                <Pencil className="size-3" /> Editar pessoas
              </button>
            </div>
            {funcao.membros.length ? funcao.membros.map((m) => (
              <div key={m} className="flex items-center gap-2 text-sm">
                <Avatar nome={nomePessoa(m)} className="size-6 text-[10px]" /> {nomePessoa(m)}
              </div>
            )) : <p className="text-xs text-destructive">Ninguém nesta função ainda.</p>}
          </div>
        )}
        {tipo && tipo !== "funcao" && campoNome("Nome que aparece no desenho")}
        {tipo === "gerente_loja" && (
          <Campo_ rotulo="Campo do formulário com a loja">
            <Select value={resp.campoLoja ?? ""} onValueChange={(v) => mudarResp({ campoLoja: v })}>
              <SelectTrigger><SelectValue placeholder="Escolha o campo…" /></SelectTrigger>
              <SelectContent>
                {camposLoja.map((c) => <SelectItem key={c.id} value={c.id}>{c.rotulo}</SelectItem>)}
              </SelectContent>
            </Select>
          </Campo_>
        )}
        {tipo === "grupo" && (
          <Campo_ rotulo="Grupo do AD">
            <Input defaultValue={resp.grupo ?? ""} placeholder="Ex.: Gerencia-Comercial"
              onBlur={(e) => mudarResp({ grupo: e.target.value })} />
          </Campo_>
        )}
        {tipo === "procedure" && (
          <>
            <Campo_ rotulo="Procedure">
              <Select value={resp.procedure ?? ""} onValueChange={(v) => {
                const p = catalogo.find((x) => x.nome === v);
                mudarResp({ procedure: v, parametros: p ? ligarParametros(p.parametros, campos) : {} });
              }}>
                <SelectTrigger><SelectValue placeholder="Escolha…" /></SelectTrigger>
                <SelectContent>
                  {procsResp.map((p) => <SelectItem key={p.nome} value={p.nome}>{p.nome}</SelectItem>)}
                </SelectContent>
              </Select>
            </Campo_>
            {proc && (
              <LigacaoParametros parametros={proc.parametros} ligados={resp.parametros ?? {}}
                opcoes={campos.map((c) => ({ valor: c.id, rotulo: c.rotulo }))}
                aoMudar={(l) => mudarResp({ parametros: l })} />
            )}
          </>
        )}
      </div>
    );
  }

  // ---- atividade humana ----
  if (ehHumano(elemento.type)) {
    const lanes = servico("elementRegistry").getAll().filter((e: Elemento) => e.type === "bpmn:Lane");
    const lane = raiaDoElemento(elemento, lanes);
    const tipo = (etapa?.tipo === "aprovacao" ? "aprovacao" : "tarefa") as "tarefa" | "aprovacao";
    return (
      <div className="flex flex-col gap-4">
        {cabecalho}
        {campoNome("Nome da atividade")}
        <Campo_ rotulo="Tipo">
          <Segmentado<"tarefa" | "aprovacao"> rotulo="Tipo da atividade" valor={tipo}
            aoMudar={(v) => { tiposNovos[elemento.id] = v; mudarEtapa({ tipo: v }); }}
            opcoes={[{ valor: "tarefa", rotulo: "Tarefa" }, { valor: "aprovacao", rotulo: "Aprovação" }]} />
        </Campo_>
        <Campo_ rotulo="Prazo (dias úteis)">
          <Input type="number" min={0} max={60} defaultValue={etapa?.prazoDiasUteis ?? 1}
            onBlur={(e) => mudarEtapa({ prazoDiasUteis: e.target.value === "" ? null : Number(e.target.value) })} />
        </Campo_>
        <div className="rounded-lg border border-border bg-muted/50 p-3 text-xs">
          <span className="text-muted-foreground">Quem faz: </span>
          {lane ? <strong>{lane.businessObject.name || "Função"}</strong> : <span className="text-destructive">coloque a atividade dentro de uma função</span>}
        </div>
      </div>
    );
  }

  // ---- automação ----
  if (elemento.type === "bpmn:ServiceTask" || elemento.type === "bpmn:ScriptTask") {
    const acoes = catalogo.filter((p) => p.tipo === "acao");
    const proc = catalogo.find((p) => p.nome === etapa?.procedure);
    const origens = [
      { valor: "$protocolo", rotulo: "Sistema: protocolo" },
      { valor: "$solicitante", rotulo: "Sistema: quem pediu" },
      ...campos.map((c) => ({ valor: c.id, rotulo: c.rotulo })),
    ];
    return (
      <div className="flex flex-col gap-4">
        {cabecalho}
        {campoNome("Nome da automação")}
        <Campo_ rotulo="Procedure executada">
          <Select value={etapa?.procedure ?? ""} onValueChange={(v) => {
            const p = catalogo.find((x) => x.nome === v);
            mudarEtapa({ procedure: v, parametros: p ? ligarParametros(p.parametros, campos) : {} });
          }}>
            <SelectTrigger><SelectValue placeholder="Escolha…" /></SelectTrigger>
            <SelectContent>
              {acoes.map((p) => <SelectItem key={p.nome} value={p.nome}>{p.nome}</SelectItem>)}
            </SelectContent>
          </Select>
        </Campo_>
        {proc && <p className="text-xs text-muted-foreground">{proc.descricao}</p>}
        {proc && (
          <LigacaoParametros parametros={proc.parametros} ligados={etapa?.parametros ?? {}} opcoes={origens}
            aoMudar={(l) => mudarEtapa({ parametros: l })} />
        )}
      </div>
    );
  }

  // ---- decisão ----
  if (elemento.type === "bpmn:ExclusiveGateway") {
    const cond = (etapa?.se && "campo" in etapa.se ? etapa.se : { campo: "", op: "=", valor: "" }) as {
      campo: string; op: string; valor?: unknown;
    };
    const campoCond = campos.find((c) => c.id === cond.campo);
    const saidas: Elemento[] = elemento.outgoing ?? [];
    return (
      <div className="flex flex-col gap-4">
        {cabecalho}
        {campoNome("Pergunta (ex.: Pedido Cross?)")}
        <Campo_ rotulo="Se o campo">
          <Select value={cond.campo} onValueChange={(v) => mudarEtapa({ se: { ...cond, campo: v } })}>
            <SelectTrigger><SelectValue placeholder="Escolha o campo…" /></SelectTrigger>
            <SelectContent>{campos.map((c) => <SelectItem key={c.id} value={c.id}>{c.rotulo}</SelectItem>)}</SelectContent>
          </Select>
        </Campo_>
        <Campo_ rotulo="Operação">
          <Select value={cond.op} onValueChange={(v) => mudarEtapa({ se: { ...cond, op: v } })}>
            <SelectTrigger><SelectValue /></SelectTrigger>
            <SelectContent>{OPERADORES.map((o) => <SelectItem key={o.op} value={o.op}>{o.rotulo}</SelectItem>)}</SelectContent>
          </Select>
        </Campo_>
        {!["vazio", "preenchido"].includes(cond.op) && (
          <Campo_ rotulo="Valor">
            {campoCond?.opcoes.length ? (
              <Select value={String(cond.valor ?? "")} onValueChange={(v) => mudarEtapa({ se: { ...cond, valor: v } })}>
                <SelectTrigger><SelectValue placeholder="Escolha…" /></SelectTrigger>
                <SelectContent>{campoCond.opcoes.map((o) => <SelectItem key={o.valor} value={o.valor}>{o.rotulo}</SelectItem>)}</SelectContent>
              </Select>
            ) : (
              <Input defaultValue={String(cond.valor ?? "")} onBlur={(e) => {
                const bruto = e.target.value;
                mudarEtapa({ se: { ...cond, valor: bruto !== "" && !Number.isNaN(Number(bruto)) ? Number(bruto) : bruto } });
              }} />
            )}
          </Campo_>
        )}
        <div className="flex flex-col gap-2">
          <Label className="text-xs text-muted-foreground">Saídas</Label>
          {saidas.length === 0 && <p className="text-xs text-muted-foreground">Ligue duas setas saindo da decisão.</p>}
          {saidas.map((s) => (
            <div key={s.id} className="flex items-center justify-between gap-2 rounded-lg border border-border px-3 py-2 text-xs">
              <span className="truncate">→ {s.businessObject.targetRef?.name || "etapa"}</span>
              <Segmentado<string> rotulo="Resposta desta saída" valor={s.businessObject.name === "Não" ? "Não" : s.businessObject.name === "Sim" ? "Sim" : ""}
                aoMudar={(v) => servico("modeling").updateLabel(s, v)}
                opcoes={[{ valor: "Sim", rotulo: "Sim" }, { valor: "Não", rotulo: "Não" }]} />
            </div>
          ))}
        </div>
      </div>
    );
  }

  // ---- seta, pool, início, fim ----
  const rotulos: Record<string, string> = {
    "bpmn:Participant": "Nome do processo", "bpmn:SequenceFlow": "Rótulo da seta",
    "bpmn:StartEvent": "Nome do início", "bpmn:EndEvent": "Nome do fim",
  };
  return (
    <div className={cn("flex flex-col gap-4")}>
      {cabecalho}
      {campoNome(rotulos[elemento.type] ?? "Nome")}
    </div>
  );
}
