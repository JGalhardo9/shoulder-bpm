import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type PedidoResumo } from "../api";
import { quando } from "./formatos";

export const COR_STATUS: Record<string, string> = {
  em_andamento: "status status-andamento",
  concluida: "status status-ok",
  reprovada: "status status-reprovado",
  erro_automacao: "status status-erro",
};

export default function Acompanhar() {
  const [pedidos, setPedidos] = useState<PedidoResumo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api.meusPedidos().then(setPedidos).catch(() => setErro("Não foi possível carregar seus pedidos."));
  }, []);

  return (
    <>
      <section className="cartao cartao-destaque">
        <h1>Acompanhar</h1>
      </section>

      {erro && <p className="aviso-erro">{erro}</p>}
      {pedidos && pedidos.length === 0 && (
        <div className="vazio">
          Você ainda não abriu nenhum pedido. <Link to="/processos">Ver processos</Link>
        </div>
      )}

      <div className="lista-cartoes">
        {pedidos?.map((p) => (
          <Link key={p.protocolo} to={`/pedidos/${p.protocolo}`} className="cartao cartao-pedido">
            <span className="cartao-linha">
              <span className="flex min-w-0 items-center gap-2">
                <span className="selo-sigla">{p.processo}</span>
                <strong className="truncate">{p.nome_processo}</strong>
              </span>
              <span className="selo-protocolo">#{p.protocolo}</span>
            </span>
            <span className="progresso-pedido" aria-hidden="true">
              {Array.from({ length: p.etapas_total }, (_, i) => (
                <span key={i} className={i < p.etapas_feitas ? "feito" : i === p.etapas_feitas && p.status === "em_andamento" ? "atual" : ""} />
              ))}
            </span>
            <span className="cartao-linha">
              <span className={COR_STATUS[p.status]}>{p.situacao}</span>
              <span className="legenda">aberto em {quando(p.criada_em)}</span>
            </span>
          </Link>
        ))}
      </div>
    </>
  );
}
