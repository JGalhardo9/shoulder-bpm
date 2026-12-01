import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, type Inicio as DadosInicio, type ProcessoResumo, type Usuario } from "../api";

function primeiroNome(nome: string) {
  return nome.split(" ")[0];
}

export default function Inicio({ usuario }: { usuario: Usuario }) {
  const [dados, setDados] = useState<DadosInicio | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [termo, setTermo] = useState("");
  const [resultado, setResultado] = useState<ProcessoResumo[] | null>(null);

  useEffect(() => {
    api.inicio().then(setDados).catch(() => setErro("Não foi possível carregar o Início."));
  }, []);

  const buscar = async (e: FormEvent) => {
    e.preventDefault();
    if (!termo.trim()) return;
    setResultado(await api.buscarProcessos(termo.trim()));
  };

  return (
    <>
      <section className="cartao cartao-destaque">
        <h1>Olá, {primeiroNome(usuario.nome)}. O que você precisa resolver?</h1>
        <form className="busca" onSubmit={buscar} role="search">
          <label htmlFor="busca" className="rotulo" style={{ flexBasis: "100%" }}>
            Descreva com suas palavras, a gente encontra o processo certo.
          </label>
          <input
            id="busca"
            type="search"
            value={termo}
            onChange={(e) => setTermo(e.target.value)}
            placeholder="Ex.: liberar acesso para funcionária nova"
          />
          <button type="submit" className="botao botao-grande">Buscar</button>
        </form>
        {resultado !== null && resultado.length === 0 && (
          <div className="vazio">Nenhum processo encontrado para “{termo}”.</div>
        )}
        {dados && dados.mais_usados.length === 0 && resultado === null && (
          <p className="legenda" style={{ margin: 0 }}>
            Ainda não há processos publicados.
          </p>
        )}
      </section>

      {usuario.eh_dev && (
        <section className="faixa-admin" aria-label="Administração">
          <div>
            <strong>Administração</strong>
            <span>Construtor de processos, fontes de dados e fila de atenção.</span>
          </div>
          <Link to="/admin" className="botao">Abrir administração</Link>
        </section>
      )}

      {erro && <p className="aviso-erro">{erro}</p>}

      <div className="grade-2">
        <section id="tarefas" className="cartao">
          <div className="cabecalho-cartao">
            <h2>Minhas tarefas</h2>
            <span className="legenda">ordenadas por prazo</span>
          </div>
          {dados && dados.tarefas.length === 0 && (
            <div className="vazio">Nenhuma tarefa com você agora.</div>
          )}
        </section>

        <section className="cartao">
          <div className="cabecalho-cartao">
            <h2>Minhas solicitações</h2>
          </div>
          {dados && dados.solicitacoes.length === 0 && (
            <div className="vazio">Você ainda não abriu nenhuma solicitação.</div>
          )}
        </section>
      </div>
    </>
  );
}
