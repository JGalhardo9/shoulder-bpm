import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type ProcessoNoConstrutor } from "../api";
import { quando } from "./formatos";

export default function ConstrutorLista() {
  const [processos, setProcessos] = useState<ProcessoNoConstrutor[] | null>(null);
  const [novo, setNovo] = useState({ codigo: "", nome: "", area: "" });
  const [erro, setErro] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    api.construtorProcessos().then(setProcessos).catch((e: Error) => setErro(e.message));
  }, []);

  const criar = async (e: FormEvent) => {
    e.preventDefault();
    setErro(null);
    try {
      const r = await api.criarProcesso(novo.codigo.trim().toUpperCase(), novo.nome.trim(), novo.area.trim());
      navigate(`/admin/construtor/${encodeURIComponent(r.processo.codigo)}`);
    } catch (err) {
      setErro((err as Error).message);
    }
  };

  return (
    <>
      <section className="cartao cartao-destaque">
        <h1>Construtor de processos</h1>
        <p className="rotulo" style={{ margin: 0 }}>
          Processos são desenhados aqui, sem programar: formulário, etapas, responsáveis, prazos e
          automações. Publicar cria uma versão nova; pedidos em andamento terminam na versão em que começaram.
        </p>
      </section>

      <section className="cartao">
        <h2>Novo processo</h2>
        <form className="linha-form" onSubmit={criar}>
          <label className="campo" style={{ flex: "0 1 140px" }}>
            Código
            <input required placeholder="RH.01" pattern="[A-Za-z]{2,5}\.\d{2}" title="Ex.: RH.01"
              value={novo.codigo} onChange={(e) => setNovo({ ...novo, codigo: e.target.value })} />
          </label>
          <label className="campo" style={{ flex: "1 1 260px" }}>
            Nome
            <input required minLength={3} placeholder="Pedido de uniforme" value={novo.nome}
              onChange={(e) => setNovo({ ...novo, nome: e.target.value })} />
          </label>
          <label className="campo" style={{ flex: "0 1 180px" }}>
            Área
            <input required placeholder="RH" value={novo.area} onChange={(e) => setNovo({ ...novo, area: e.target.value })} />
          </label>
          <button type="submit" className="botao">Criar</button>
        </form>
        {erro && <p role="alert" className="aviso aviso-erro-caixa">{erro}</p>}
      </section>

      <section className="cartao">
        <h2>Processos</h2>
        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th scope="col">Processo</th>
                <th scope="col">Versão no ar</th>
                <th scope="col">Situação</th>
                <th scope="col"><span className="visualmente-oculto">Ação</span></th>
              </tr>
            </thead>
            <tbody>
              {processos?.map((p) => (
                <tr key={p.codigo}>
                  <td>
                    <strong>{p.codigo} · {p.nome}</strong>
                    <div className="legenda">{p.area}</div>
                  </td>
                  <td>
                    {p.versao_publicada ? `v${p.versao_publicada}` : "—"}
                    {p.publicado_em && <div className="legenda">por {p.publicado_por} em {quando(p.publicado_em)}</div>}
                  </td>
                  <td>
                    {p.tem_rascunho
                      ? <span className="status status-andamento">Alterações não publicadas</span>
                      : <span className="legenda">Publicado</span>}
                  </td>
                  <td style={{ textAlign: "right" }}>
                    <Link className="botao botao-secundario botao-pequeno" to={`/admin/construtor/${encodeURIComponent(p.codigo)}`}>
                      Editar
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
