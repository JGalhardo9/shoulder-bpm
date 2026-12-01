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
    if (corpo.detail?.campos) throw new ErrosDeCampo(corpo.detail.campos);
    const detalhe = Array.isArray(corpo.detail) ? "Confira os dados informados." : corpo.detail;
    throw new Error(detalhe ?? `Erro ${r.status}`);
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

export interface AreaAdmin {
  id: string;
  titulo: string;
  descricao: string;
  fase: number;
  disponivel: boolean;
}

export interface UsuarioAdmin {
  id: number;
  login: string;
  nome: string;
  email: string | null;
  admin_marcado: boolean;
  admin_pelo_grupo: boolean;
  eh_admin: boolean;
  cadastrado_por: string | null;
  criado_em: string;
  ultimo_login_em: string | null;
}

export interface EventoUsuario {
  em: string;
  por: string;
  alvo: string;
  acao: string;
}

export interface ProcessoResumo {
  codigo: string;
  nome: string;
  area: string;
  descricao: string;
}

export type TipoCampo =
  | "texto" | "texto_longo" | "numero" | "data" | "escolha_unica" | "escolha_multipla"
  | "lista" | "anexo" | "tabela" | "informativo";

export type Condicao =
  | { campo: string; op: string; valor?: unknown }
  | { e: Condicao[] }
  | { ou: Condicao[] }
  | { nao: Condicao };

export interface Campo {
  id: string;
  tipo: TipoCampo;
  rotulo: string;
  ajuda: string | null;
  obrigatorio: boolean;
  somenteLeitura: boolean;
  padrao: unknown;
  opcoes: { valor: string; rotulo: string }[];
  lista: { procedure: string; parametros: Record<string, string>; preenche: Record<string, string> } | null;
  mostrarQuando: Condicao | null;
  largura: number;
  texto: string | null;
}

export interface Passo {
  titulo: string;
  secoes: { titulo: string | null; campos: Campo[] }[];
}

export interface Etapa {
  id: string;
  tipo: "inicio" | "aprovacao" | "tarefa" | "regra" | "automacao" | "aviso" | "fim";
  titulo: string;
  responsavel: { descricao: string } | null;
  prazoDiasUteis: number | null;
}

export interface Processo extends ProcessoResumo {
  versao: number;
  formulario: { passos: Passo[] };
  etapas: Etapa[];
}

export interface OpcaoLista {
  valor: string;
  rotulo: string;
  extras: Record<string, unknown>;
}

export interface SolicitacaoCriada {
  protocolo: string;
  situacao: string;
  responsavel: string | null;
  prazo_dias_uteis: number | null;
}

export interface SolicitacaoResumo {
  protocolo: string;
  processo: string;
  nome_processo: string;
  situacao: string;
  criada_em: string;
}

/** Erro 422 da API com mensagens por campo. */
export class ErrosDeCampo extends Error {
  constructor(public campos: Record<string, string>) {
    super("Confira os campos destacados.");
  }
}

export const api = {
  me: () => requisicao<Usuario>("/api/me"),
  configLogin: () => requisicao<ConfigLogin>("/auth/config"),
  devLogin: (login: string) =>
    requisicao<Usuario>("/auth/dev-login", {
      method: "POST",
      body: JSON.stringify({ login }),
    }),
  logout: () => requisicao<{ ok: boolean }>("/auth/logout", { method: "POST" }),
  processos: (q = "") =>
    requisicao<ProcessoResumo[]>(`/api/processos?q=${encodeURIComponent(q)}`),
  processo: (codigo: string) => requisicao<Processo>(`/api/processos/${encodeURIComponent(codigo)}`),
  opcoes: (codigo: string, campo: string, valores: Record<string, string>) =>
    requisicao<OpcaoLista[]>(
      `/api/processos/${encodeURIComponent(codigo)}/campos/${campo}/opcoes?` +
        new URLSearchParams(valores).toString(),
    ),
  enviar: (codigo: string, respostas: Record<string, unknown>) =>
    requisicao<SolicitacaoCriada>(`/api/processos/${encodeURIComponent(codigo)}/solicitacoes`, {
      method: "POST",
      body: JSON.stringify({ respostas }),
    }),
  minhasSolicitacoes: () => requisicao<SolicitacaoResumo[]>("/api/solicitacoes/minhas"),
  adminAreas: () => requisicao<AreaAdmin[]>("/api/admin/areas"),
  usuarios: () => requisicao<UsuarioAdmin[]>("/api/admin/usuarios"),
  historicoUsuarios: () => requisicao<EventoUsuario[]>("/api/admin/usuarios/historico"),
  cadastrarUsuario: (email: string, admin: boolean) =>
    requisicao<UsuarioAdmin>("/api/admin/usuarios", {
      method: "POST",
      body: JSON.stringify({ email, admin }),
    }),
  mudarAdmin: (id: number, admin: boolean) =>
    requisicao<UsuarioAdmin>(`/api/admin/usuarios/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ admin }),
    }),
};
