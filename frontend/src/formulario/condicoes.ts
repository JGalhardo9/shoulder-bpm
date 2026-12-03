// Mesmo interpretador da API (backend/app/formularios/condicoes.py): operadores fixos, sem eval.
import type { Campo, Condicao } from "../api";

export type Respostas = Record<string, unknown>;

const vazio = (v: unknown) =>
  v === null || v === undefined || v === "" || (Array.isArray(v) && v.length === 0);

const numero = (v: unknown) => (typeof v === "boolean" ? NaN : Number(v));

function comparar(fn: (a: number, b: number) => boolean) {
  return (a: unknown, b: unknown) => {
    if (vazio(a)) return false;
    const x = numero(a);
    const y = numero(b);
    return !Number.isNaN(x) && !Number.isNaN(y) && fn(x, y);
  };
}

const OPERADORES: Record<string, (a: unknown, b: unknown) => boolean> = {
  "=": (a, b) => a === b,
  "!=": (a, b) => a !== b,
  ">": comparar((a, b) => a > b),
  ">=": comparar((a, b) => a >= b),
  "<": comparar((a, b) => a < b),
  "<=": comparar((a, b) => a <= b),
  contem: (a, b) =>
    Array.isArray(a)
      ? a.includes(b)
      : typeof a === "string" && a.toLowerCase().includes(String(b).toLowerCase()),
  vazio: (a) => vazio(a),
  preenchido: (a) => !vazio(a),
};

export function avaliar(c: Condicao | null | undefined, r: Respostas): boolean {
  if (!c) return true;
  if ("e" in c) return c.e.every((x) => avaliar(x, r));
  if ("ou" in c) return c.ou.some((x) => avaliar(x, r));
  if ("nao" in c) return !avaliar(c.nao, r);
  const op = OPERADORES[c.op];
  return op ? op(r[c.campo], c.valor) : false;
}

export const visivel = (campo: Campo, r: Respostas) => avaliar(campo.mostrarQuando, r);

export function errosDoPasso(campos: Campo[], r: Respostas): Record<string, string> {
  const erros: Record<string, string> = {};
  for (const c of campos) {
    if (c.tipo === "informativo" || c.tipo === "consulta" || !visivel(c, r)) continue;
    const valor = r[c.id];
    if (c.obrigatorio && vazio(valor)) {
      erros[c.id] = c.tipo === "tabela" ? "Adicione pelo menos uma linha." : "Campo obrigatório.";
      continue;
    }
    if (c.tipo === "tabela" && Array.isArray(valor)) {
      valor.some((linha: Record<string, unknown>, n: number) => {
        const faltando = c.colunas.find((col) => col.obrigatorio && vazio(linha[col.id]));
        if (faltando) erros[c.id] = `Linha ${n + 1}: preencha “${faltando.rotulo}”.`;
        return Boolean(faltando);
      });
    }
  }
  return erros;
}

export { vazio };
