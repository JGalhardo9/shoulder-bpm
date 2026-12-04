import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type ProcessoResumo, type Usuario } from "../api";

function primeiroNome(nome: string) {
  return nome.split(" ")[0];
}

export default function Processos({ usuario }: { usuario: Usuario }) {
  const navigate = useNavigate();
  const [termo, setTermo] = useState("");
  const [buscado, setBuscado] = useState("");
  const [processos, setProcessos] = useState<ProcessoResumo[] | null>(null);
  const [sugestoes, setSugestoes] = useState<ProcessoResumo[]>([]);
  const [aberta, setAberta] = useState(false);
  const [destaque, setDestaque] = useState(0);
  const [erro, setErro] = useState<string | null>(null);
  const caixa = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api
      .processos(buscado)
      .then(setProcessos)
      .catch(() => setErro("Não foi possível carregar os processos."));
  }, [buscado]);

  // a lista da barra de busca acompanha o que se digita (com uma pequena espera)
  useEffect(() => {
    const t = setTimeout(() => {
      api.processos(termo.trim()).then((l) => { setSugestoes(l); setDestaque(0); }).catch(() => setSugestoes([]));
    }, 150);
    return () => clearTimeout(t);
  }, [termo]);

  // fecha a lista ao clicar fora
  useEffect(() => {
    const fora = (e: MouseEvent) => {
      if (caixa.current && !caixa.current.contains(e.target as Node)) setAberta(false);
    };
    document.addEventListener("mousedown", fora);
    return () => document.removeEventListener("mousedown", fora);
  }, []);

  const abrir = (p: ProcessoResumo) => navigate(`/processos/${encodeURIComponent(p.codigo)}`);

  const buscar = (e: FormEvent) => {
    e.preventDefault();
    if (aberta && sugestoes[destaque]) {
      abrir(sugestoes[destaque]);
      return;
    }
    setBuscado(termo.trim());
  };

  const teclas = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setAberta(true);
      setDestaque((d) => Math.min(d + 1, sugestoes.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setDestaque((d) => Math.max(d - 1, 0));
    } else if (e.key === "Escape") {
      setAberta(false);
    }
  };

  const areas = [...new Set((processos ?? []).map((p) => p.area))];

  return (
    <>
      <section className="cartao cartao-destaque" style={{ overflow: "visible", position: "relative", zIndex: 5 }}>
        <h1>Olá, {primeiroNome(usuario.nome)}. Escolha o processo desejado</h1>
        <form className="busca" onSubmit={buscar} role="search">
          <label htmlFor="busca" className="rotulo" style={{ flexBasis: "100%" }}>
            Descreva com suas palavras ou digite o código do processo.
          </label>
          <div ref={caixa} className="busca-caixa">
            <input
              id="busca"
              type="search"
              role="combobox"
              aria-expanded={aberta}
              aria-controls="lista-processos"
              aria-autocomplete="list"
              autoComplete="off"
              value={termo}
              onFocus={() => setAberta(true)}
              onKeyDown={teclas}
              onChange={(e) => {
                setTermo(e.target.value);
                setAberta(true);
                if (!e.target.value) setBuscado("");
              }}
              placeholder="Ex.: liberar acesso para funcionária nova"
            />
            {aberta && (
              <ul id="lista-processos" role="listbox" className="busca-lista">
                {sugestoes.length === 0 ? (
                  <li className="busca-vazia">Nenhum processo encontrado.</li>
                ) : (
                  sugestoes.map((p, i) => (
                    <li key={p.codigo} role="option" aria-selected={i === destaque}
                      className={i === destaque ? "ativa" : ""}
                      onMouseEnter={() => setDestaque(i)}
                      onMouseDown={(e) => { e.preventDefault(); abrir(p); }}>
                      <span className="selo-sigla">{p.codigo}</span>
                      <span className="min-w-0 flex-1">
                        <strong className="block truncate">{p.nome}</strong>
                        <span className="legenda block truncate">{p.area}{p.descricao ? ` · ${p.descricao}` : ""}</span>
                      </span>
                    </li>
                  ))
                )}
              </ul>
            )}
          </div>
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
