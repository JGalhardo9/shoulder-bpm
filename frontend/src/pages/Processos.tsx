import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, type ProcessoResumo, type Usuario } from "../api";

function primeiroNome(nome: string) {
  return nome.split(" ")[0];
}

export default function Processos({ usuario }: { usuario: Usuario }) {
  const [termo, setTermo] = useState("");
  const [buscado, setBuscado] = useState("");
  const [processos, setProcessos] = useState<ProcessoResumo[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api
      .processos(buscado)
      .then(setProcessos)
      .catch(() => setErro("Não foi possível carregar os processos."));
  }, [buscado]);

  const buscar = (e: FormEvent) => {
    e.preventDefault();
    setBuscado(termo.trim());
  };

  const areas = [...new Set((processos ?? []).map((p) => p.area))];

  return (
    <>
      <section className="cartao cartao-destaque">
        <h1>Olá, {primeiroNome(usuario.nome)}. O que você precisa resolver?</h1>
        <form className="busca" onSubmit={buscar} role="search">
          <label htmlFor="busca" className="rotulo" style={{ flexBasis: "100%" }}>
            Descreva com suas palavras ou digite o código do processo.
          </label>
          <input
            id="busca"
            type="search"
            value={termo}
            onChange={(e) => {
              setTermo(e.target.value);
              if (!e.target.value) setBuscado("");
            }}
            placeholder="Ex.: liberar acesso para funcionária nova"
          />
          <button type="submit" className="botao botao-grande">Buscar</button>
        </form>
      </section>

      {erro && <p className="aviso-erro">{erro}</p>}

      {processos && processos.length === 0 && (
        <div className="vazio">
          Nenhum processo encontrado para “{buscado}”. Tente outras palavras.
        </div>
      )}

      {areas.map((area) => (
        <section key={area} className="grupo-processos" aria-labelledby={`area-${area}`}>
          <h2 id={`area-${area}`} className="titulo-grupo">{area}</h2>
          <div className="grade-processos">
            {processos!
              .filter((p) => p.area === area)
              .map((p) => (
                <Link key={p.codigo} to={`/processos/${encodeURIComponent(p.codigo)}`}
                  className="cartao cartao-processo">
                  <span className="codigo-processo">{p.codigo}</span>
                  <strong>{p.nome}</strong>
                  <span className="legenda">{p.descricao}</span>
                  <span className="acao-processo">Abrir solicitação →</span>
                </Link>
              ))}
          </div>
        </section>
      ))}
    </>
  );
}
