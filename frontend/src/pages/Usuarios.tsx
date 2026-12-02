import { AnimatePresence, motion } from "motion/react";
import { Check, Mail, Pencil, Plus, Search, Store, Trash2, UserMinus, UserPlus, Users } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { api, type EventoUsuario, type Funcao, type Loja, type Perfil, type Usuario, type UsuarioAdmin } from "@/api";
import { Confirmacao } from "@/components/Confirmacao";
import { DialogoFuncao } from "@/components/DialogoFuncao";
import { toast } from "@/components/ui/avisos";
import { Avatar, Badge, Card, Input, Label, Skeleton } from "@/components/ui/basicos";
import { Button } from "@/components/ui/button";
import { Segmentado, SelecaoMultipla } from "@/components/ui/escolhas";
import {
  Dialog,
  DialogContent,
  Dica,
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
  SheetContent,
  TooltipProvider,
} from "@/components/ui/sobreposicoes";
import { cn } from "@/lib/utils";

const formatoData = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
const quando = (iso: string | null) => (iso ? formatoData.format(new Date(iso)) : "Nunca entrou");

/** Acesso ao sistema (o que a pessoa pode fazer). As funções (papéis nos processos) ficam na outra aba. */
const ACESSO: Record<Perfil, string> = { usuario: "Usuário comum", gerente: "Gerente de loja", admin: "Admin" };
type Filtro = "todos" | Perfil;
type Aba = "pessoas" | "funcoes";
type Cobertura = { marcas: string[]; lojas: string[] };

// ---------------- escolha de marcas e lojas ----------------

function EscolhaCobertura({ lojas, valor, aoMudar }: { lojas: Loja[]; valor: Cobertura; aoMudar: (c: Cobertura) => void }) {
  const marcas = [...new Set(lojas.map((l) => l.marca))];
  const cobertas = new Set(lojas.filter((l) => valor.marcas.includes(l.marca)).map((l) => l.id));
  const total = new Set([...cobertas, ...valor.lojas]).size;

  const alternarMarca = (m: string) => {
    const marcada = !valor.marcas.includes(m);
    const daMarca = new Set(lojas.filter((l) => l.marca === m).map((l) => l.id));
    aoMudar({
      marcas: marcada ? [...valor.marcas, m] : valor.marcas.filter((x) => x !== m),
      lojas: marcada ? valor.lojas.filter((x) => !daMarca.has(x)) : valor.lojas,
    });
  };

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <Label>Marcas inteiras</Label>
        <div className="grid gap-2">
          {marcas.map((m) => {
            const ativa = valor.marcas.includes(m);
            const qtd = lojas.filter((l) => l.marca === m).length;
            return (
              <button
                key={m}
                type="button"
                aria-pressed={ativa}
                onClick={() => alternarMarca(m)}
                className={cn(
                  "group flex items-center gap-3 border px-4 py-3 text-left transition-all duration-200 rounded-xl",
                  "hover:-translate-y-0.5 hover:shadow-[0_10px_24px_-14px_rgba(15,23,42,0.35)]",
                  ativa ? "border-primary bg-primary/5" : "border-border bg-card hover:border-primary",
                )}
              >
                <span className={cn("flex size-5 items-center justify-center border transition-colors rounded-[3px]", ativa ? "border-primary bg-primary text-white" : "border-input group-hover:border-primary")}>
                  {ativa && <Check className="size-3.5" strokeWidth={3} />}
                </span>
                <span className="flex-1 font-semibold text-lg">{m}</span>
                <span className="text-xs text-muted-foreground">{qtd} lojas</span>
              </button>
            );
          })}
        </div>
      </div>
      <div className="flex flex-col gap-2">
        <Label>Lojas avulsas</Label>
        <SelecaoMultipla
          placeholder="Adicionar lojas de outras marcas…"
          opcoes={lojas.filter((l) => !cobertas.has(l.id)).map((l) => ({ valor: l.id, rotulo: l.nome, grupo: l.marca }))}
          valores={valor.lojas}
          aoMudar={(v) => aoMudar({ ...valor, lojas: v })}
        />
      </div>
      <motion.p key={total} initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} className="flex items-center gap-2 text-sm text-muted-foreground">
        <Store className="size-4" /> {total} loja{total === 1 ? "" : "s"} no total
      </motion.p>
    </div>
  );
}

// ---------------- tela ----------------

export default function Usuarios({ eu }: { eu: Usuario }) {
  const [usuarios, setUsuarios] = useState<UsuarioAdmin[] | null>(null);
  const [historico, setHistorico] = useState<EventoUsuario[]>([]);
  const [funcoes, setFuncoes] = useState<Funcao[]>([]);
  const [lojas, setLojas] = useState<Loja[]>([]);
  const [aba, setAba] = useState<Aba>("pessoas");
  const [busca, setBusca] = useState("");
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [novoAberto, setNovoAberto] = useState(false);
  const [novo, setNovo] = useState<{ email: string; perfil: Perfil } & Cobertura>({ email: "", perfil: "usuario", marcas: [], lojas: [] });
  const [editando, setEditando] = useState<({ usuario: UsuarioAdmin } & Cobertura) | null>(null);
  const [funcaoAberta, setFuncaoAberta] = useState<{ funcao: Funcao | null } | null>(null);
  const [removendo, setRemovendo] = useState<UsuarioAdmin | null>(null);
  const [apagandoFuncao, setApagandoFuncao] = useState<Funcao | null>(null);
  const [ocupado, setOcupado] = useState(false);

  const nomeLoja = (id: string) => lojas.find((l) => l.id === id)?.nome ?? id;
  const nomeFuncao = (id: string) => funcoes.find((f) => f.id === id)?.nome ?? id;
  const nomePessoa = (login: string) => usuarios?.find((u) => u.login === login)?.nome ?? login;

  const carregar = useCallback(async () => {
    const [u, h, f] = await Promise.all([api.usuarios(), api.historicoUsuarios(), api.funcoes()]);
    setUsuarios(u);
    setHistorico(h);
    setFuncoes(f);
  }, []);

  useEffect(() => {
    api.lojas().then(setLojas).catch(() => undefined);
    carregar().catch((e: Error) => toast.error(e.message));
  }, [carregar]);

  const executar = async (acao: () => Promise<string>) => {
    setOcupado(true);
    try {
      toast.success(await acao());
      await carregar();
      return true;
    } catch (err) {
      toast.error((err as Error).message);
      return false;
    } finally {
      setOcupado(false);
    }
  };

  const cadastrar = async (e: FormEvent) => {
    e.preventDefault();
    const ger = novo.perfil === "gerente";
    if (ger && !novo.marcas.length && !novo.lojas.length) {
      toast.error("Escolha pelo menos uma marca ou loja para o gerente.");
      return;
    }
    const ok = await executar(async () => {
      const u = await api.cadastrarUsuario(novo.email.trim(), novo.perfil, ger ? novo.marcas : [], ger ? novo.lojas : []);
      return `${u.login} cadastrado como ${ACESSO[u.perfil].toLowerCase()}.`;
    });
    if (ok) {
      setNovo({ email: "", perfil: "usuario", marcas: [], lojas: [] });
      setNovoAberto(false);
    }
  };

  const mudarAcesso = (u: UsuarioAdmin, perfil: Perfil) => {
    if (perfil === "gerente") {
      setEditando({ usuario: u, marcas: u.marcas, lojas: u.lojas });
      return;
    }
    void executar(async () => {
      const r = await api.mudarPerfil(u.id, perfil, [], []);
      return `${r.nome} agora é ${ACESSO[r.perfil].toLowerCase()}.`;
    });
  };

  const salvarLojas = async () => {
    if (!editando) return;
    const ok = await executar(async () => {
      const r = await api.mudarPerfil(editando.usuario.id, "gerente", editando.marcas, editando.lojas);
      return `${r.nome} agora é gerente de ${r.total_lojas} loja${r.total_lojas === 1 ? "" : "s"}.`;
    });
    if (ok) setEditando(null);
  };

  const remover = async () => {
    if (!removendo) return;
    const alvo = removendo;
    const ok = await executar(async () => {
      await api.removerUsuario(alvo.id);
      return `Acesso de ${alvo.nome} removido.`;
    });
    if (ok) setRemovendo(null);
  };

  const apagarFuncao = async () => {
    if (!apagandoFuncao) return;
    const alvo = apagandoFuncao;
    const ok = await executar(async () => {
      await api.apagarFuncao(alvo.id);
      return `Função “${alvo.nome}” apagada.`;
    });
    if (ok) setApagandoFuncao(null);
  };

  const contagem = (f: Filtro) => (usuarios ?? []).filter((u) => f === "todos" || u.perfil === f).length;
  const visiveis = useMemo(() => {
    const termo = busca.trim().toLowerCase();
    return (usuarios ?? []).filter(
      (u) => (filtro === "todos" || u.perfil === filtro) && (!termo || `${u.nome} ${u.login} ${u.email ?? ""}`.toLowerCase().includes(termo)),
    );
  }, [usuarios, filtro, busca]);

  const textoEvento = (h: EventoUsuario) => {
    if (h.acao === "removeu") return "removeu o acesso de";
    const cob = [...h.marcas.map((m) => `${m} (todas)`), ...h.lojas.map(nomeLoja)].join(", ");
    return `${h.acao === "cadastrou" ? "cadastrou como" : "definiu como"} ${ACESSO[h.perfil].toLowerCase()}${cob ? ` (${cob})` : ""}`;
  };

  return (
    <TooltipProvider delayDuration={200}>
      <div className="flex flex-col gap-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-col gap-4">
            <h1 className="text-4xl">Usuários</h1>
            <Segmentado<Aba>
              rotulo="Seção"
              valor={aba}
              aoMudar={setAba}
              opcoes={[
                { valor: "pessoas", rotulo: "Pessoas", contagem: usuarios?.length },
                { valor: "funcoes", rotulo: "Funções", contagem: funcoes.length },
              ]}
            />
          </div>
          {aba === "pessoas" ? (
            <Button onClick={() => setNovoAberto(true)}>
              <UserPlus /> Adicionar usuário
            </Button>
          ) : (
            <Button onClick={() => setFuncaoAberta({ funcao: null })}>
              <Plus /> Nova função
            </Button>
          )}
        </div>

        {aba === "funcoes" && (
          <ListaFuncoes funcoes={funcoes} nomePessoa={nomePessoa}
            aoEditar={(f) => setFuncaoAberta({ funcao: f })} aoApagar={setApagandoFuncao} />
        )}

        {aba === "pessoas" && (
          <>
            <Card className="gap-5 p-0">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-6 py-4">
                <Segmentado<Filtro>
                  rotulo="Filtrar por acesso"
                  valor={filtro}
                  aoMudar={setFiltro}
                  opcoes={[
                    { valor: "todos", rotulo: "Todos", contagem: contagem("todos") },
                    { valor: "admin", rotulo: "Admins", contagem: contagem("admin") },
                    { valor: "gerente", rotulo: "Gerentes", contagem: contagem("gerente") },
                    { valor: "usuario", rotulo: "Usuários comuns", contagem: contagem("usuario") },
                  ]}
                />
                <div className="relative w-full sm:w-72">
                  <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
                  <Input aria-label="Buscar usuário" placeholder="Buscar por nome ou e-mail" className="pl-9" value={busca} onChange={(e) => setBusca(e.target.value)} />
                </div>
              </div>

              <div className="overflow-x-auto px-2 pb-2">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-left text-[11px] tracking-wider text-muted-foreground uppercase">
                      <th scope="col" className="px-4 py-2 font-semibold">Usuário</th>
                      <th scope="col" className="px-4 py-2 font-semibold">Último acesso</th>
                      <th scope="col" className="px-4 py-2 font-semibold">Acesso</th>
                      <th scope="col" className="px-4 py-2 font-semibold">Lojas</th>
                      <th scope="col" className="px-4 py-2 font-semibold">Funções</th>
                      <th scope="col" className="w-12 px-2 py-2"><span className="sr-only">Ações</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {usuarios === null &&
                      Array.from({ length: 4 }, (_, i) => (
                        <tr key={i}>
                          <td className="px-4 py-3"><div className="flex items-center gap-3"><Skeleton className="size-9" /><div className="flex flex-col gap-1.5"><Skeleton className="h-3.5 w-32" /><Skeleton className="h-3 w-44" /></div></div></td>
                          <td className="px-4 py-3"><Skeleton className="h-3.5 w-24" /></td>
                          <td className="px-4 py-3"><Skeleton className="h-9 w-40" /></td>
                          <td className="px-4 py-3"><Skeleton className="h-5 w-28" /></td>
                          <td className="px-4 py-3"><Skeleton className="h-5 w-24" /></td>
                          <td />
                        </tr>
                      ))}
                    <AnimatePresence initial={false}>
                      {visiveis.map((u, i) => (
                        <motion.tr
                          key={u.id}
                          layout
                          initial={{ opacity: 0, y: 6 }}
                          animate={{ opacity: 1, y: 0, transition: { delay: Math.min(i * 0.03, 0.3) } }}
                          exit={{ opacity: 0, x: -12 }}
                          className="group border-t border-border/70 transition-colors hover:bg-secondary/50"
                        >
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-3">
                              <Avatar nome={u.nome} className="transition-transform duration-200 group-hover:scale-105" />
                              <div className="min-w-0">
                                <div className="flex items-center gap-2 font-semibold">
                                  {u.nome}
                                  {u.login === eu.login && <Badge variant="outline">você</Badge>}
                                </div>
                                <div className="flex items-center gap-1 text-xs text-muted-foreground"><Mail className="size-3" />{u.email ?? u.login}</div>
                              </div>
                            </div>
                          </td>
                          <td className="px-4 py-3 text-muted-foreground">{quando(u.ultimo_login_em)}</td>
                          <td className="px-4 py-3">
                            {u.admin_pelo_grupo ? (
                              <Dica texto="Admin pelo grupo do AD: só pode ser tirado no AD" lado="top">
                                <span><Badge variant="forte">Admin · AD</Badge></span>
                              </Dica>
                            ) : (
                              <Select value={u.perfil_marcado} onValueChange={(v) => mudarAcesso(u, v as Perfil)} disabled={ocupado}>
                                <SelectTrigger aria-label={`Acesso de ${u.nome}`} className="h-9 w-44 transition-colors hover:border-primary">
                                  <SelectValue />
                                </SelectTrigger>
                                <SelectContent>
                                  <SelectItem value="usuario">Usuário comum</SelectItem>
                                  <SelectItem value="gerente">Gerente de loja</SelectItem>
                                  <SelectItem value="admin">Admin</SelectItem>
                                </SelectContent>
                              </Select>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            {u.perfil === "gerente" ? (
                              <button
                                type="button"
                                onClick={() => setEditando({ usuario: u, marcas: u.marcas, lojas: u.lojas })}
                                className="group/lojas flex flex-wrap items-center gap-1.5 text-left"
                                aria-label={`Editar lojas de ${u.nome}`}
                              >
                                {u.marcas.map((m) => <Badge key={m} variant="forte">{m} · todas</Badge>)}
                                {u.lojas.length > 0 && (
                                  <Dica texto={u.lojas.map(nomeLoja).join(", ")} lado="top">
                                    <span><Badge>+{u.lojas.length} avulsa{u.lojas.length === 1 ? "" : "s"}</Badge></span>
                                  </Dica>
                                )}
                                <span className="text-xs text-muted-foreground transition-colors group-hover/lojas:text-foreground group-hover/lojas:underline">
                                  {u.total_lojas} lojas · editar
                                </span>
                              </button>
                            ) : (
                              <span className="text-muted-foreground">—</span>
                            )}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap gap-1.5">
                              {u.funcoes.length
                                ? u.funcoes.map((f) => <Badge key={f}>{nomeFuncao(f)}</Badge>)
                                : <span className="text-muted-foreground">—</span>}
                            </div>
                          </td>
                          <td className="px-2 py-3 text-right">
                            {u.login !== eu.login && !u.admin_pelo_grupo && (
                              <Dica texto="Remover acesso" lado="left">
                                <Button variant="ghost" size="icon" aria-label={`Remover acesso de ${u.nome}`}
                                  className="text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100 hover:bg-destructive/10 hover:text-destructive"
                                  onClick={() => setRemovendo(u)}>
                                  <UserMinus />
                                </Button>
                              </Dica>
                            )}
                          </td>
                        </motion.tr>
                      ))}
                    </AnimatePresence>
                    {usuarios !== null && visiveis.length === 0 && (
                      <tr><td colSpan={6} className="px-4 py-10 text-center text-muted-foreground">Ninguém encontrado.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card>
              <h2 className="text-2xl">Histórico</h2>
              {historico.length === 0 ? (
                <p className="py-6 text-center text-sm text-muted-foreground">Nenhuma mudança de acesso ainda.</p>
              ) : (
                <ol className="flex flex-col">
                  <AnimatePresence initial={false}>
                    {historico.map((h) => (
                      <motion.li
                        key={`${h.em}-${h.alvo}-${h.acao}`}
                        initial={{ opacity: 0, x: -8 }}
                        animate={{ opacity: 1, x: 0 }}
                        className="flex flex-wrap items-baseline gap-x-4 gap-y-1 border-t border-border/70 px-2 py-3 text-sm transition-colors first:border-t-0 hover:bg-secondary/40"
                      >
                        <span className="w-32 shrink-0 text-xs text-muted-foreground">{quando(h.em)}</span>
                        <span><strong>{h.por}</strong> {textoEvento(h)}: <strong>{h.alvo}</strong></span>
                      </motion.li>
                    ))}
                  </AnimatePresence>
                </ol>
              )}
            </Card>
          </>
        )}
      </div>

      {/* ---------- adicionar usuário ---------- */}
      <Dialog open={novoAberto} onOpenChange={setNovoAberto}>
        <DialogContent titulo="Adicionar usuário" className="max-w-xl">
          <form onSubmit={cadastrar} className="flex flex-col gap-5">
            <div className="flex flex-col gap-2">
              <Label htmlFor="novo-email">E-mail</Label>
              <Input id="novo-email" type="email" required autoFocus placeholder="nome@empresa.com.br"
                value={novo.email} onChange={(e) => setNovo({ ...novo, email: e.target.value })} />
            </div>
            <div className="flex flex-col gap-2">
              <Label>Acesso</Label>
              <Segmentado<Perfil>
                rotulo="Acesso"
                valor={novo.perfil}
                aoMudar={(p) => setNovo({ ...novo, perfil: p })}
                opcoes={[
                  { valor: "usuario", rotulo: "Usuário comum" },
                  { valor: "gerente", rotulo: "Gerente de loja" },
                  { valor: "admin", rotulo: "Admin" },
                ]}
              />
            </div>
            <AnimatePresence initial={false}>
              {novo.perfil === "gerente" && (
                <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
                  <EscolhaCobertura lojas={lojas} valor={novo} aoMudar={(c) => setNovo({ ...novo, ...c })} />
                </motion.div>
              )}
            </AnimatePresence>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="ghost" onClick={() => setNovoAberto(false)}>Cancelar</Button>
              <Button type="submit" disabled={ocupado}>Adicionar</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* ---------- lojas do gerente (painel lateral) ---------- */}
      <Dialog open={editando !== null} onOpenChange={(v) => !v && setEditando(null)}>
        {editando && (
          <SheetContent titulo={`Lojas de ${editando.usuario.nome}`}>
            <EscolhaCobertura lojas={lojas} valor={editando} aoMudar={(c) => setEditando({ ...editando, ...c })} />
            <div className="mt-auto flex justify-end gap-2 border-t border-border pt-4">
              <Button variant="ghost" onClick={() => setEditando(null)}>Cancelar</Button>
              <Button variant="forte" disabled={ocupado || (!editando.marcas.length && !editando.lojas.length)} onClick={salvarLojas}>
                Salvar como gerente
              </Button>
            </div>
          </SheetContent>
        )}
      </Dialog>

      {/* ---------- função: criar / editar ---------- */}
      <DialogoFuncao
        aberto={funcaoAberta !== null}
        funcao={funcaoAberta?.funcao}
        usuarios={usuarios ?? []}
        aoFechar={() => setFuncaoAberta(null)}
        aoSalvar={() => {
          setFuncaoAberta(null);
          void carregar();
        }}
      />

      {/* ---------- confirmações ---------- */}
      <Confirmacao
        aberto={removendo !== null}
        titulo={`Remover o acesso de ${removendo?.nome ?? ""}?`}
        texto="A pessoa não entra mais no sistema e sai de todas as funções. Os pedidos dela continuam no histórico. Para devolver o acesso, é só adicioná-la de novo."
        botao="Remover acesso"
        ocupado={ocupado}
        aoConfirmar={remover}
        aoFechar={() => setRemovendo(null)}
      />
      <Confirmacao
        aberto={apagandoFuncao !== null}
        titulo={`Apagar a função “${apagandoFuncao?.nome ?? ""}”?`}
        texto="As pessoas continuam no sistema; só a função deixa de existir. Funções em uso num processo não podem ser apagadas."
        botao="Apagar função"
        ocupado={ocupado}
        aoConfirmar={apagarFuncao}
        aoFechar={() => setApagandoFuncao(null)}
      />
    </TooltipProvider>
  );
}

// ---------------- funções ----------------

function ListaFuncoes({ funcoes, nomePessoa, aoEditar, aoApagar }: {
  funcoes: Funcao[];
  nomePessoa: (login: string) => string;
  aoEditar: (f: Funcao) => void;
  aoApagar: (f: Funcao) => void;
}) {
  if (!funcoes.length) {
    return (
      <Card className="items-center py-14 text-center text-sm text-muted-foreground">
        <Users className="size-8 text-muted-foreground/60" />
        Nenhuma função ainda.
      </Card>
    );
  }
  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      <AnimatePresence initial={false}>
        {funcoes.map((f, i) => (
          <motion.div key={f.id} layout initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0, transition: { delay: Math.min(i * 0.04, 0.3) } }} exit={{ opacity: 0, scale: 0.97 }}>
            <Card className="group h-full gap-4 transition-all duration-200 hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-[0_12px_28px_-16px_rgba(79,70,229,0.45)]">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <h3 className="truncate text-lg font-semibold">{f.nome}</h3>
                  <p className="text-xs text-muted-foreground">{f.membros.length} pessoa{f.membros.length === 1 ? "" : "s"}</p>
                </div>
                <div className="flex gap-1 opacity-60 transition-opacity group-hover:opacity-100">
                  <Dica texto="Editar" lado="top">
                    <Button variant="ghost" size="icon" aria-label={`Editar ${f.nome}`} onClick={() => aoEditar(f)}><Pencil /></Button>
                  </Dica>
                  <Dica texto="Apagar" lado="top">
                    <Button variant="ghost" size="icon" aria-label={`Apagar ${f.nome}`}
                      className="hover:bg-destructive/10 hover:text-destructive" onClick={() => aoApagar(f)}><Trash2 /></Button>
                  </Dica>
                </div>
              </div>
              {f.membros.length ? (
                <ul className="flex flex-col gap-2">
                  {f.membros.map((m) => (
                    <li key={m} className="flex items-center gap-2.5 text-sm">
                      <Avatar nome={nomePessoa(m)} className="size-7 text-[11px]" />
                      {nomePessoa(m)}
                    </li>
                  ))}
                </ul>
              ) : (
                <button type="button" onClick={() => aoEditar(f)}
                  className="rounded-lg border border-dashed border-border py-4 text-sm text-muted-foreground transition-colors hover:border-primary hover:text-primary">
                  Adicionar pessoas
                </button>
              )}
            </Card>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
