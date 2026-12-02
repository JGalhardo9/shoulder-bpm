import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type TarefaResumo } from "../api";
import { prazoTexto, quando } from "./formatos";

export default function MinhasTarefas() {
  const [tarefas, setTarefas] = useState<TarefaResumo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api.minhasTarefas().then(setTarefas).catch(() => setErro("Não foi possível carregar as tarefas."));
  }, []);

  return (
    <>
      <section className="cartao cartao-destaque">
        <h1>Minhas tarefas</h1>
        <p className="rotulo" style={{ margin: 0 }}>
          Pedidos esperando uma decisão sua, ordenados por prazo. Atrasadas aparecem primeiro.
        </p>
      </section>

      {erro && <p className="aviso-erro">{erro}</p>}
      {tarefas && tarefas.length === 0 && <div className="vazio">Nenhuma tarefa com você agora.</div>}

      <div className="lista-cartoes">
        {tarefas?.map((t) => {
          const prazo = prazoTexto(t.prazo, t.atrasada, t.vence_hoje);
          return (
            <Link key={t.id} to={`/pedidos/${t.protocolo}`}
              className={`cartao cartao-linha${t.atrasada ? " atrasada" : t.vence_hoje ? " vence-hoje" : ""}`}>
              <span className="cartao-linha-texto">
                <strong>{t.titulo} · {t.nome_processo}</strong>
                <span className="legenda">
                  {t.processo} · #{t.protocolo} · aberto por {t.solicitante} em {quando(t.criada_em)}
                </span>
              </span>
              <span className={prazo.classe}>{prazo.texto}</span>
            </Link>
          );
        })}
      </div>
    </>
  );
}
