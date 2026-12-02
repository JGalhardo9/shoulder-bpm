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
  colunas: Campo[];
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
}

export type StatusPedido = "em_andamento" | "concluida" | "reprovada" | "erro_automacao";

export interface TarefaResumo {
  id: number;
  titulo: string;
  protocolo: string;
  processo: string;
  nome_processo: string;
  solicitante: string;
  criada_em: string;
  prazo: string | null;
  atrasada: boolean;
  vence_hoje: boolean;
}

export interface PedidoResumo {
  protocolo: string;
  processo: string;
  nome_processo: string;
  status: StatusPedido;
  situacao: string;
  criada_em: string;
  etapas_total: number;
  etapas_feitas: number;
}

export interface EtapaLinha {
  id: string;
  titulo: string;
  tipo: string;
  estado: "feito" | "atual" | "pendente" | "cancelado" | "erro";
  responsavel: string | null;
  prazo: string | null;
  concluida_por: string | null;
  concluida_em: string | null;
}

export interface EventoPedido {
  em: string;
  tipo: string;
  titulo: string;
  detalhe: string | null;
  usuario: string | null;
}

export interface Pedido {
  protocolo: string;
  processo: string;
  nome_processo: string;
  status: StatusPedido;
  situacao: string;
  solicitante: string;
  criada_em: string;
  concluida_em: string | null;
  etapas: EtapaLinha[];
  eventos: EventoPedido[];
  dados: { titulo: string; campos: { rotulo: string; valor: string; linhas: Record<string, string>[] | null }[] }[];
  minha_tarefa: { id: number; titulo: string; tipo: string; versao: number } | null;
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
  opcoes: (codigo: string, campo: string, valores: Record<string, string>, coluna?: string) =>
    requisicao<OpcaoLista[]>(
      `/api/processos/${encodeURIComponent(codigo)}/campos/${campo}/opcoes?` +
        new URLSearchParams(coluna ? { ...valores, coluna } : valores).toString(),
    ),
  enviar: (codigo: string, respostas: Record<string, unknown>) =>
    requisicao<SolicitacaoCriada>(`/api/processos/${encodeURIComponent(codigo)}/solicitacoes`, {
      method: "POST",
      body: JSON.stringify({ respostas }),
    }),
  minhasTarefas: () => requisicao<TarefaResumo[]>("/api/tarefas/minhas"),
  decidir: (tarefa: number, decisao: string, observacao: string, versao: number) =>
    requisicao<Pedido>(`/api/tarefas/${tarefa}/decisao`, {
      method: "POST",
      body: JSON.stringify({ decisao, observacao, versao }),
    }),
  meusPedidos: () => requisicao<PedidoResumo[]>("/api/pedidos/meus"),
  pedido: (protocolo: string) => requisicao<Pedido>(`/api/pedidos/${encodeURIComponent(protocolo)}`),
  comentar: (protocolo: string, texto: string) =>
    requisicao<Pedido>(`/api/pedidos/${encodeURIComponent(protocolo)}/comentarios`, {
      method: "POST",
      body: JSON.stringify({ texto }),
    }),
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
