export class NaoAutenticado extends Error {}

async function requisicao<T>(caminho: string, init?: RequestInit): Promise<T> {
  const r = await fetch(caminho, {
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (r.status === 401) throw new NaoAutenticado();
  if (!r.ok) {
    const corpo = await r.json().catch(() => ({}));
    throw new Error(corpo.detail ?? `Erro ${r.status}`);
  }
  return r.json() as Promise<T>;
}

export interface Usuario {
  id: number;
  login: string;
  nome: string;
  email: string | null;
  grupos: string[];
  eh_dev: boolean;
}

export interface ConfigLogin {
  okta: boolean;
  dev_login: boolean;
}

export interface ProcessoResumo {
  codigo: string;
  nome: string;
  area: string;
  descricao: string | null;
}

export interface TarefaResumo {
  id: number;
  titulo: string;
  processo: string;
  protocolo: string;
  prazo: string | null;
}

export interface SolicitacaoResumo {
  protocolo: string;
  titulo: string;
  situacao: string;
  etapas_total: number;
  etapas_concluidas: number;
}

export interface AreaAdmin {
  id: string;
  titulo: string;
  descricao: string;
  fase: number;
  disponivel: boolean;
}

export interface Inicio {
  mais_usados: ProcessoResumo[];
  tarefas: TarefaResumo[];
  solicitacoes: SolicitacaoResumo[];
}

export const api = {
  me: () => requisicao<Usuario>("/api/me"),
  configLogin: () => requisicao<ConfigLogin>("/auth/config"),
  devLogin: (login: string, nome: string, grupos: string[]) =>
    requisicao<Usuario>("/auth/dev-login", {
      method: "POST",
      body: JSON.stringify({ login, nome, grupos }),
    }),
  logout: () => requisicao<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  inicio: () => requisicao<Inicio>("/api/inicio"),
  adminAreas: () => requisicao<AreaAdmin[]>("/api/admin/areas"),
  buscarProcessos: (q: string) =>
    requisicao<ProcessoResumo[]>(`/api/processos/busca?q=${encodeURIComponent(q)}`),
};
