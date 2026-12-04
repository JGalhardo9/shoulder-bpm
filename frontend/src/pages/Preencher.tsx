import { ArrowLeft } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ErrosDeCampo, type Campo, type Processo } from "../api";
import CampoFormulario from "../formulario/CampoFormulario";
import { errosDoPasso, visivel, vazio, type Respostas } from "../formulario/condicoes";

const chaveRascunho = (codigo: string) => `bpm.rascunho.${codigo}`;

function lerRascunho(codigo: string): Respostas | null {
  try {
    const bruto = localStorage.getItem(chaveRascunho(codigo));
    return bruto ? (JSON.parse(bruto) as Respostas) : null;
  } catch {
    return null;
  }
}

function salvarRascunho(codigo: string, r: Respostas | null) {
  try {
    if (r) localStorage.setItem(chaveRascunho(codigo), JSON.stringify(r));
    else localStorage.removeItem(chaveRascunho(codigo));
  } catch {
    /* navegador sem armazenamento: segue sem rascunho */
  }
}

function textoResposta(campo: Campo, v: unknown, rotulosLista: Record<string, string>) {
  if (vazio(v)) return "—";
  if (campo.tipo === "lista") return rotulosLista[campo.id] ?? String(v);
  if (campo.tipo === "escolha_unica") return campo.opcoes.find((o) => o.valor === v)?.rotulo ?? String(v);
  if (campo.tipo === "escolha_multipla")
    return (v as string[]).map((x) => campo.opcoes.find((o) => o.valor === x)?.rotulo ?? x).join(", ");
  if (campo.tipo === "data" && typeof v === "string") return v.split("-").reverse().join("/");
  if (campo.tipo === "anexo" && Array.isArray(v)) return v.map((a: { nome: string }) => a.nome).join(", ");
  if (campo.tipo === "tabela" && Array.isArray(v)) return `${v.length} linha${v.length === 1 ? "" : "s"}`;
  return String(v);
}

export default function Preencher() {
  const { codigo = "" } = useParams();
  const [processo, setProcesso] = useState<Processo | null>(null);
  const [respostas, setRespostas] = useState<Respostas>({});
  const [rotulosLista, setRotulosLista] = useState<Record<string, string>>({});
  const [passo, setPasso] = useState(0);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [erroGeral, setErroGeral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [enviado, setEnviado] = useState(false);
  const navigate = useNavigate();
  // lido uma única vez, antes de qualquer salvamento
  const [rascunho] = useState(() => lerRascunho(codigo));
  const [alterado, setAlterado] = useState(false);

  useEffect(() => {
    api
      .processo(codigo)
      .then((p) => {
        const iniciais: Respostas = {};
        for (const passo of p.formulario.passos)
          for (const s of passo.secoes)
            for (const c of s.campos) if (c.padrao !== null) iniciais[c.id] = c.padrao;
        // campos somente leitura sempre com o valor atual do sistema
        const somenteLeitura = Object.fromEntries(
          p.formulario.passos.flatMap((ps) => ps.secoes.flatMap((s) => s.campos))
            .filter((c) => c.somenteLeitura).map((c) => [c.id, c.padrao]),
        );
        setRespostas({ ...iniciais, ...(rascunho ?? {}), ...somenteLeitura });
        setProcesso(p);
      })
      .catch(() => setErroGeral("Processo não encontrado."));
  }, [codigo, rascunho]);

  // salvamento automático do rascunho neste navegador (só depois de a pessoa mexer)
  useEffect(() => {
    if (processo && alterado && !enviado) salvarRascunho(codigo, respostas);
  }, [codigo, processo, respostas, alterado, enviado]);

  const guardarRotulo = useCallback(
    (id: string, rotulo: string) => setRotulosLista((m) => (m[id] === rotulo ? m : { ...m, [id]: rotulo })),
    [],
  );

  const passos = processo?.formulario.passos ?? [];
  const naRevisao = passo === passos.length;
  const camposDoPasso = useMemo(
    () => (naRevisao ? [] : (passos[passo]?.secoes.flatMap((s) => s.campos) ?? [])),
    [passos, passo, naRevisao],
  );

  if (erroGeral && !processo) return <p className="aviso-erro">{erroGeral}</p>;
  if (!processo) return null;

  const mudar = (id: string, valor: unknown, extras?: Record<string, unknown>) => {
    setAlterado(true);
    setRespostas((r) => {
      const novo = { ...r, [id]: valor };
      const campo = passos.flatMap((p) => p.secoes.flatMap((s) => s.campos)).find((c) => c.id === id);
      if (campo?.lista && extras) {
        for (const [coluna, destino] of Object.entries(campo.lista.preenche)) novo[destino] = extras[coluna] ?? "";
      }
      return novo;
    });
    setErros((e) => {
      const { [id]: _removido, ...resto } = e;
      return resto;
    });
  };

  const avancar = () => {
    const e = errosDoPasso(camposDoPasso, respostas);
    setErros(e);
    if (Object.keys(e).length === 0) {
      setPasso((p) => p + 1);
      window.scrollTo({ top: 0 });
    } else {
      document.getElementById(`campo-${Object.keys(e)[0]}`)?.focus();
    }
  };

  const enviar = async () => {
    setEnviando(true);
    setErroGeral(null);
    try {
      const { protocolo } = await api.enviar(codigo, respostas);
      setEnviado(true);
      salvarRascunho(codigo, null);
      navigate(`/pedidos/${protocolo}`, { state: { enviado: true } });
    } catch (err) {
      if (err instanceof ErrosDeCampo) {
        setErros(err.campos);
        const primeiro = passos.findIndex((p) =>
          p.secoes.some((s) => s.campos.some((c) => c.id in err.campos)),
        );
        if (primeiro >= 0) setPasso(primeiro);
      }
      setErroGeral((err as Error).message);
    } finally {
      setEnviando(false);
    }
  };

  const descartar = () => {
    salvarRascunho(codigo, null);
    window.location.reload();
  };

  const etapasHumanas = processo.etapas.filter((e) => e.tipo !== "inicio" && e.tipo !== "fim");

  return (
    <>
      <section className="cartao cabecalho-form">
        <Link to="/processos" className="voltar"><ArrowLeft aria-hidden="true" /> Processos</Link>
        <span className="codigo-processo">{processo.codigo} · {processo.area}</span>
        <h1>{processo.nome}</h1>
        <ol className="progresso" aria-label="Passos do formulário">
          {[...passos.map((p, i) => p.titulo || `Passo ${i + 1}`), "Resumo"].map((titulo, i) => (
            <li key={i} className={i === passo ? "atual" : i < passo ? "feito" : ""}
              aria-current={i === passo ? "step" : undefined}>
              <span className="numero">{i + 1}</span>
              <span className="titulo">{titulo}</span>
            </li>
          ))}
        </ol>
        {rascunho && passo === 0 && (
          <p className="legenda" style={{ margin: 0 }}>
            Recuperamos o rascunho que você começou.{" "}
            <button type="button" className="botao-link" onClick={descartar}>Começar do zero</button>
          </p>
        )}
      </section>

      {erroGeral && <p role="alert" className="aviso aviso-erro-caixa">{erroGeral}</p>}

      {!naRevisao &&
        passos[passo].secoes.map((secao, i) => {
          const campos = secao.campos.filter((c) => visivel(c, respostas));
          if (campos.length === 0) return null;
          return (
            <section key={i} className="cartao">
              {secao.titulo && <h2 className="titulo-secao">{secao.titulo}</h2>}
              <div className="grade-form">
                {campos.map((c) => (
                  <CampoFormulario key={c.id} codigo={codigo} campo={c} respostas={respostas}
                    erro={erros[c.id]} aoMudar={mudar} aoRotulo={guardarRotulo} />
                ))}
              </div>
            </section>
          );
        })}

      {naRevisao && (
        <>
          {passos.map((p, i) => (
            <section key={i} className="cartao">
              <div className="cabecalho-cartao">
                <h2>{p.titulo || `Passo ${i + 1}`}</h2>
                <button type="button" className="botao-link" onClick={() => setPasso(i)}>Alterar</button>
              </div>
              <dl className="revisao">
                {p.secoes.flatMap((s) => s.campos)
                  .filter((c) => c.tipo !== "informativo" && c.tipo !== "consulta" && visivel(c, respostas))
                  .map((c) => (
                    <div key={c.id}>
                      <dt>{c.rotulo}</dt>
                      <dd>{textoResposta(c, respostas[c.id], rotulosLista)}</dd>
                    </div>
                  ))}
              </dl>
            </section>
          ))}
          <section className="cartao">
            <h2>Depois de enviar</h2>
            <ol className="etapas-previstas">
              {etapasHumanas.map((e) => (
                <li key={e.id}>
                  <strong>{e.titulo}</strong>
                  <span className="legenda">
                    {e.tipo === "automacao"
                      ? "Automática, feita pelo sistema"
                      : `${e.responsavel?.descricao ?? "Responsável"}${
                          e.prazoDiasUteis !== null ? ` · prazo de ${e.prazoDiasUteis} dia${e.prazoDiasUteis === 1 ? "" : "s"} útil${e.prazoDiasUteis === 1 ? "" : "s"}` : ""
                        }`}
                  </span>
                </li>
              ))}
            </ol>
          </section>
        </>
      )}

      <div className="barra-acoes">
        {passo > 0 && (
          <button type="button" className="botao botao-secundario" onClick={() => setPasso((p) => p - 1)}>
            Voltar
          </button>
        )}
        <span className="legenda salvo">Rascunho salvo automaticamente</span>
        {naRevisao ? (
          <button type="button" className="botao botao-grande" disabled={enviando} onClick={enviar}>
            {enviando ? "Enviando…" : "Enviar solicitação"}
          </button>
        ) : (
          <button type="button" className="botao botao-grande" onClick={avancar}>Continuar</button>
        )}
      </div>
    </>
  );
}
