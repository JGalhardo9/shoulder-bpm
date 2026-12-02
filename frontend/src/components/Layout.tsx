import { AnimatePresence, motion } from "motion/react";
import {
  Activity,
  Briefcase,
  ChevronsLeft,
  Database,
  LayoutDashboard,
  LayoutGrid,
  ListChecks,
  LogOut,
  Search,
  Settings2,
  ShieldAlert,
  Users,
  Workflow,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useOutlet } from "react-router-dom";
import { api, type Usuario } from "@/api";
import { BuscaRapida, type ItemNavegacao } from "@/components/BuscaRapida";
import { Avatar } from "@/components/ui/basicos";
import { Atalho } from "@/components/ui/comando";
import {
  Dica,
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
  TooltipProvider,
} from "@/components/ui/sobreposicoes";
import { cn } from "@/lib/utils";

type Item = ItemNavegacao & { contagem?: number; fim?: boolean };

const FUNCAO: Record<string, string> = { usuario: "Usuário", gerente: "Gerente", admin: "Admin" };

function lerRecolhido() {
  try {
    return localStorage.getItem("bpm.menu-recolhido") === "1";
  } catch {
    return false;
  }
}

function ItemMenu({ item, recolhido }: { item: Item; recolhido: boolean }) {
  const link = (
    <NavLink
      to={item.para}
      end={item.fim}
      className={({ isActive }) =>
        cn(
          "group relative flex h-10 items-center gap-3 px-3 text-sm transition-colors outline-none focus-visible:ring-[3px] focus-visible:ring-ring/40",
          isActive ? "font-semibold text-foreground" : "text-foreground/70 hover:bg-secondary/60 hover:text-foreground",
          recolhido && "justify-center px-0",
        )
      }
    >
      {({ isActive }) => (
        <>
          {isActive && (
            <motion.span
              layoutId="menu-ativo"
              className="absolute inset-0 border-l-2 border-primary bg-secondary"
              transition={{ type: "spring", stiffness: 500, damping: 40 }}
            />
          )}
          <item.icone className="relative size-[18px] shrink-0" strokeWidth={1.75} />
          {!recolhido && <span className="relative flex-1 truncate">{item.rotulo}</span>}
          {!!item.contagem && (
            <motion.span
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              className={cn(
                "relative flex min-w-5 items-center justify-center bg-destructive px-1.5 text-[11px] font-semibold text-white rounded-marca-sm",
                recolhido && "absolute top-1 right-2 h-4 min-w-4 px-1 text-[10px]",
              )}
            >
              {item.contagem}
            </motion.span>
          )}
        </>
      )}
    </NavLink>
  );
  return recolhido ? <Dica texto={item.rotulo}>{link}</Dica> : link;
}

export default function Layout({ usuario, aoSair }: { usuario: Usuario; aoSair: () => void }) {
  const local = useLocation();
  const saida = useOutlet();
  const [tarefas, setTarefas] = useState(0);
  const [recolhido, setRecolhido] = useState(lerRecolhido);
  const [busca, setBusca] = useState(false);

  useEffect(() => {
    const atualizar = () => api.minhasTarefas().then((t) => setTarefas(t.length)).catch(() => undefined);
    atualizar();
    window.addEventListener("bpm:tarefas-mudaram", atualizar);
    return () => window.removeEventListener("bpm:tarefas-mudaram", atualizar);
  }, [local.pathname]);

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setBusca((v) => !v);
      }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, []);

  const alternarMenu = () =>
    setRecolhido((v) => {
      try {
        localStorage.setItem("bpm.menu-recolhido", v ? "0" : "1");
      } catch {
        /* sem armazenamento: só nesta sessão */
      }
      return !v;
    });

  const naAdmin = usuario.eh_dev && local.pathname.startsWith("/admin");
  const workspace: Item[] = [
    { rotulo: "Processos", para: "/processos", icone: LayoutGrid },
    { rotulo: "Minhas tarefas", para: "/tarefas", icone: ListChecks, contagem: tarefas },
    { rotulo: "Acompanhar", para: "/acompanhar", icone: Activity },
  ];
  const admin: Item[] = [
    { rotulo: "Painel", para: "/admin", icone: LayoutDashboard, fim: true },
    { rotulo: "Usuários", para: "/admin/usuarios", icone: Users },
    { rotulo: "Construtor", para: "/admin/construtor", icone: Workflow },
    { rotulo: "Fontes de dados", para: "/admin/catalogo", icone: Database },
    { rotulo: "Fila de atenção", para: "/admin/atencao", icone: ShieldAlert },
  ];
  const itens = naAdmin ? admin : workspace;
  const telas: ItemNavegacao[] = usuario.eh_dev ? [...workspace, ...admin] : workspace;

  const menuUsuario = (compacto: boolean) => (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          className={cn(
            "flex w-full items-center gap-3 p-2 text-left transition-colors outline-none hover:bg-secondary/60 focus-visible:ring-[3px] focus-visible:ring-ring/40",
            compacto && "justify-center p-1",
          )}
          aria-label="Menu do usuário"
        >
          <Avatar nome={usuario.nome} />
          {!compacto && (
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold">{usuario.nome}</span>
              <span className="block truncate text-xs text-muted-foreground">{FUNCAO[usuario.perfil] ?? "Usuário"}</span>
            </span>
          )}
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent side={compacto ? "bottom" : "top"} align={compacto ? "end" : "start"} className="w-60">
        <DropdownMenuLabel>
          <span className="block font-semibold">{usuario.nome}</span>
          <span className="block text-xs text-muted-foreground">{usuario.email ?? usuario.login}</span>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={aoSair}>
          <LogOut /> Sair
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );

  return (
    <TooltipProvider delayDuration={200}>
      <div className="flex min-h-screen bg-background">
        {/* ---------- menu lateral (computador) ---------- */}
        <motion.aside
          initial={false}
          animate={{ width: recolhido ? 76 : 256 }}
          transition={{ type: "spring", stiffness: 400, damping: 40 }}
          className="sticky top-0 hidden h-screen shrink-0 flex-col overflow-hidden border-r border-border bg-card md:flex"
        >
          <div className={cn("flex h-16 items-center px-5", recolhido && "justify-center px-0")}>
            <Link to={naAdmin ? "/admin" : "/processos"} aria-label="Ir para a tela inicial">
              {recolhido ? (
                <img src="/marca/simbolo-taffy.png" alt="shoulder" className="h-7 w-auto" />
              ) : (
                <img src="/marca/logo-taffy.png" alt="shoulder" className="h-6 w-auto" />
              )}
            </Link>
          </div>

          {usuario.eh_dev && !recolhido && (
            <div className="mx-4 mb-4 grid grid-cols-2 border border-primary p-0.5 rounded-marca">
              {[
                { rotulo: "Workspace", para: "/processos", ativo: !naAdmin },
                { rotulo: "Administração", para: "/admin", ativo: naAdmin },
              ].map((e) => (
                <Link key={e.para} to={e.para} aria-current={e.ativo ? "page" : undefined}
                  className={cn("relative py-1.5 text-center text-[13px] font-medium transition-colors", e.ativo ? "text-foreground" : "text-muted-foreground hover:text-foreground")}>
                  {e.ativo && (
                    <motion.span layoutId="espaco-ativo" className="absolute inset-0 bg-primary rounded-marca-sm"
                      transition={{ type: "spring", stiffness: 500, damping: 40 }} />
                  )}
                  <span className="relative">{e.rotulo}</span>
                </Link>
              ))}
            </div>
          )}

          <div className="px-3 pb-3">
            <button
              type="button"
              onClick={() => setBusca(true)}
              className={cn(
                "flex h-9 w-full items-center gap-2 border border-border bg-background px-3 text-sm text-muted-foreground transition-colors hover:border-primary",
                recolhido && "justify-center px-0",
              )}
              aria-label="Busca rápida"
            >
              <Search className="size-4" />
              {!recolhido && <><span className="flex-1 text-left">Buscar…</span><Atalho>Ctrl K</Atalho></>}
            </button>
          </div>

          <nav aria-label="Menu principal" className="flex flex-1 flex-col gap-0.5 px-3">
            {itens.map((i) => <ItemMenu key={i.para} item={i} recolhido={recolhido} />)}
            {usuario.eh_dev && recolhido && (
              <ItemMenu recolhido item={naAdmin
                ? { rotulo: "Ir para o Workspace", para: "/processos", icone: Briefcase }
                : { rotulo: "Ir para a Administração", para: "/admin", icone: Settings2 }} />
            )}
          </nav>

          <div className="flex flex-col gap-1 border-t border-border p-3">
            {menuUsuario(recolhido)}
            <button
              type="button"
              onClick={alternarMenu}
              className={cn("flex h-8 items-center gap-2 px-2 text-xs text-muted-foreground transition-colors hover:text-foreground", recolhido && "justify-center")}
              aria-label={recolhido ? "Expandir menu" : "Recolher menu"}
            >
              <ChevronsLeft className={cn("size-4 transition-transform duration-300", recolhido && "rotate-180")} />
              {!recolhido && "Recolher"}
            </button>
          </div>
        </motion.aside>

        <div className="flex min-w-0 flex-1 flex-col">
          {/* ---------- topo (celular) ---------- */}
          <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-card/95 px-4 backdrop-blur md:hidden">
            <Link to="/processos"><img src="/marca/logo-taffy.png" alt="shoulder" className="h-5 w-auto" /></Link>
            <div className="flex items-center gap-1">
              <button type="button" className="p-2" aria-label="Busca rápida" onClick={() => setBusca(true)}>
                <Search className="size-5" />
              </button>
              <div>{menuUsuario(true)}</div>
            </div>
          </header>

          <main className="flex-1 px-4 py-6 pb-24 md:px-10 md:py-10 md:pb-10">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={local.pathname}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                className="conteudo-interno mx-auto"
              >
                {saida}
              </motion.div>
            </AnimatePresence>
          </main>

          {/* ---------- navegação embaixo (celular) ---------- */}
          <nav aria-label="Navegação" className="fixed inset-x-0 bottom-0 z-30 grid border-t border-border bg-card/95 backdrop-blur md:hidden"
            style={{ gridTemplateColumns: `repeat(${Math.min(itens.length, 4)}, minmax(0, 1fr))` }}>
            {itens.slice(0, 4).map((i) => (
              <NavLink key={i.para} to={i.para} end={i.fim}
                className={({ isActive }) => cn("relative flex flex-col items-center gap-1 py-2.5 text-[11px]", isActive ? "font-semibold text-foreground" : "text-muted-foreground")}>
                {({ isActive }) => (
                  <>
                    {isActive && <motion.span layoutId="nav-baixo" className="absolute inset-x-6 top-0 h-0.5 bg-primary" />}
                    <i.icone className="size-5" strokeWidth={1.75} />
                    {i.rotulo}
                    {!!i.contagem && <span className="absolute top-1.5 right-[28%] min-w-4 bg-destructive px-1 text-[10px] text-white rounded-marca-sm">{i.contagem}</span>}
                  </>
                )}
              </NavLink>
            ))}
          </nav>
        </div>
      </div>
      <BuscaRapida aberta={busca} aoMudar={setBusca} telas={telas} />
    </TooltipProvider>
  );
}

