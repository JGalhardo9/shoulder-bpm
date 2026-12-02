import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { api, type Pedido } from "../api";
import { COR_STATUS } from "./Acompanhar";
import { diaMes, quando } from "./formatos";

const ROTULO_ESTADO: Record<string, string> = {
  feito: "Concluída",
  atual: "Em andamento",
  pendente: "A seguir",
  cancelado: "Não executada",
  erro: "Erro",
};

function Decisao({ pedido, aoDecidir }: { pedido: Pedido; aoDecidir: (p: Pedido) => void }) {
  const tarefa = pedido.minha_tarefa!;
  const [observacao, setObservacao] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const aprovacao = tarefa.tipo === "aprovacao";

  const decidir = async (decisao: string) => {
    if (decisao === "reprovado" && !observacao.trim()) {
      setErro("Para reprovar, escreva o motivo na observação.");
      document.getElementById("observacao")?.focus();
      return;
    }
    setEnviando(true);
    setErro(null);
    try {
      aoDecidir(await api.decidir(tarefa.id, decisao, observacao, tarefa.versao));
      window.dispatchEvent(new Event("bpm:tarefas-mudaram"));
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setEnviando(false);
    }
  };

  return (
    <section className="cartao painel-decisao" aria-labelledby="titulo-decisao">
      <h2 id="titulo-decisao">{tarefa.titulo}</h2>
      <p className="legenda" style={{ margin: 0 }}>Esta etapa está com você. Confira os dados abaixo e decida.</p>
      <label className="campo">
        Observação {aprovacao && <span className="legenda">(obrigatória para reprovar)</span>}
        <textarea id="observacao" rows={3} value={observacao} onChange={(e) => setObservacao(e.target.value)} />
      </label>
      {erro && <p role="alert" className="aviso aviso-erro-caixa">{erro}</p>}
      <div className="acoes">
        {aprovacao ? (
          <>
            <button type="button" className="botao botao-avocado" disabled={enviando} onClick={() => decidir("aprovado")}>
              Aprovar
            </button>
            <button type="button" className="botao botao-secundario" disabled={enviando} onClick={() => decidir("reprovado")}>
              Reprovar
            </button>
          </>
        ) : (
          <button type="button" className="botao" disabled={enviando} onClick={() => decidir("concluido")}>
            Concluir tarefa
          </button>
        )}
      </div>
    </section>
  );
}

export default function PedidoDetalhe() {
  const { protocolo = "" } = useParams();
  const local = useLocation();
  const recemEnviado = Boolean((local.state as { enviado?: boolean } | null)?.enviado);
  const [pedido, setPedido] = useState<Pedido | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [comentario, setComentario] = useState("");
  const [decidido, setDecidido] = useState(false);

  const carregar = useCallback(() => {
    api.pedido(protocolo).then(setPedido).catch(() => setErro("Pedido não encontrado."));
  }, [protocolo]);
  useEffect(carregar, [carregar]);

  if (erro) return <p className="aviso-erro">{erro}</p>;
  if (!pedido) return null;

  const comentar = async (e: FormEvent) => {
    e.preventDefault();
    if (!comentario.trim()) return;
    setPedido(await api.comentar(pedido.protocolo, comentario.trim()));
    setComentario("");
  };

  return (
    <>
      <section className="cartao cartao-destaque cabecalho-pedido">
        <Link to="/acompanhar" className="voltar">← Acompanhar</Link>
        <span className="codigo-processo">{pedido.processo} · aberto por {pedido.solicitante} em {quando(pedido.criada_em)}</span>
        <h1>{pedido.nome_processo}</h1>
        <p className="protocolo">Protocolo <strong>#{pedido.protocolo}</strong></p>
        <span className={COR_STATUS[pedido.status]}>{pedido.situacao}</span>
      </section>

      {recemEnviado && !decidido && (
        <p role="status" className="aviso aviso-ok">
          Solicitação enviada. Você pode acompanhar tudo por aqui ou em <Link to="/acompanhar">Acompanhar</Link>.
        </p>
      )}
      {decidido && (
        <p role="status" className="aviso aviso-ok">
          Decisão registrada. <Link to="/tarefas">Voltar para Minhas tarefas</Link>
        </p>
      )}

      {pedido.minha_tarefa && (
        <Decisao pedido={pedido} aoDecidir={(p) => { setPedido(p); setDecidido(true); window.scrollTo({ top: 0 }); }} />
      )}

      <section className="cartao">
        <h2>Etapas</h2>
        <ol className="linha-etapas">
          <li className="etapa feito">
            <span className="marcador" aria-hidden="true" />
            <span className="etapa-texto">
              <strong>Solicitação enviada</strong>
              <span className="legenda">{pedido.solicitante} · {quando(pedido.criada_em)}</span>
            </span>
          </li>
          {pedido.etapas.map((e) => (
            <li key={e.id} className={`etapa ${e.estado}`}>
              <span className="marcador" aria-hidden="true" />
              <span className="etapa-texto">
                <strong>{e.titulo}</strong>
                <span className="legenda">
                  {ROTULO_ESTADO[e.estado]}
                  {e.responsavel && e.tipo !== "fim" && !e.concluida_por && ` · ${e.responsavel}`}
                  {e.estado === "atual" && e.prazo && ` · até ${diaMes(e.prazo)}`}
                  {e.concluida_por && ` · por ${e.concluida_por} em ${quando(e.concluida_em)}`}
                </span>
              </span>
            </li>
          ))}
        </ol>
      </section>

      <div className="grade-2 grade-pedido">
        <section className="cartao">
          <h2>Histórico</h2>
          <form onSubmit={comentar} className="form-comentario">
            <label htmlFor="comentario" className="visualmente-oculto">Comentário</label>
            <textarea id="comentario" rows={2} placeholder="Escreva um comentário para quem está no pedido"
              value={comentario} onChange={(e) => setComentario(e.target.value)} />
            <button type="submit" className="botao botao-secundario botao-pequeno" disabled={!comentario.trim()}>
              Comentar
            </button>
          </form>
          <ul className="historico">
            {pedido.eventos.map((ev, i) => (
              <li key={i} className={`evento evento-${ev.tipo}`}>
                <span className="legenda">{quando(ev.em)}</span>
                <strong>{ev.tipo === "comentario" ? `${ev.usuario} comentou` : ev.titulo}</strong>
                {ev.usuario && ev.tipo !== "comentario" && <span className="legenda">por {ev.usuario}</span>}
                {ev.detalhe && <p>{ev.detalhe}</p>}
              </li>
            ))}
          </ul>
        </section>

        <section className="cartao">
          <h2>Dados do pedido</h2>
          {pedido.dados.map((passo) => (
            <div key={passo.titulo} className="bloco-dados">
              <h3>{passo.titulo}</h3>
              <dl className="revisao">
                {passo.campos.map((c) => (
                  <div key={c.rotulo} className={c.linhas ? "largura-total" : undefined}>
                    <dt>{c.rotulo}</dt>
                    {c.linhas ? (
                      <dd>
                        <div className="tabela-rolagem">
                          <table className="tabela">
                            <thead><tr>{Object.keys(c.linhas[0] ?? {}).map((k) => <th key={k} scope="col">{k}</th>)}</tr></thead>
                            <tbody>
                              {c.linhas.map((l, i) => (
                                <tr key={i}>{Object.values(l).map((v, j) => <td key={j}>{v}</td>)}</tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </dd>
                    ) : (
                      <dd>{c.valor}</dd>
                    )}
                  </div>
                ))}
              </dl>
            </div>
          ))}
        </section>
      </div>
    </>
  );
}
