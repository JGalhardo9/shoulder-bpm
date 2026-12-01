import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import type { Usuario } from "../api";

function Marca() {
  return (
    <div className="marca">
      <div className="marca-icone">
        <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none"
          stroke="#FFFFFF" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="5" cy="6" r="2" />
          <circle cx="19" cy="6" r="2" />
          <circle cx="12" cy="18" r="2" />
          <path d="M7 6h10M6 8l5 8M18 8l-5 8" />
        </svg>
      </div>
      <span>Processos</span>
    </div>
  );
}

interface Props {
  usuario: Usuario;
  aoSair: () => void;
  tarefasPendentes?: number;
}

export default function Layout({ usuario, aoSair, tarefasPendentes = 0 }: Props) {
  const [menuAberto, setMenuAberto] = useState(false);
  const local = useLocation();
  useEffect(() => setMenuAberto(false), [local.pathname]);

  const classe = ({ isActive }: { isActive: boolean }) =>
    isActive ? "menu-link ativo" : "menu-link";

  return (
    <div className="app">
      <header className="topo">
        <Marca />
        <button
          type="button"
          className="botao botao-secundario"
          aria-expanded={menuAberto}
          aria-controls="menu-principal"
          onClick={() => setMenuAberto((v) => !v)}
        >
          Menu
        </button>
      </header>

      <nav id="menu-principal" aria-label="Menu principal"
        className={menuAberto ? "menu aberto" : "menu"}>
        <Marca />
        <NavLink to="/" end className={classe}>Início</NavLink>
        <NavLink to="/nova" className={classe}>Nova solicitação</NavLink>
        <NavLink to="/tarefas" className={classe}>
          Minhas tarefas
          {tarefasPendentes > 0 && <span className="selo">{tarefasPendentes}</span>}
        </NavLink>
        <NavLink to="/acompanhar" className={classe}>Acompanhar</NavLink>

        {usuario.eh_ti && (
          <>
            <div className="menu-secao">Administração</div>
            <NavLink to="/admin/construtor" className={classe}>Construtor de processos</NavLink>
            <NavLink to="/admin/catalogo" className={classe}>Fontes de dados</NavLink>
          </>
        )}

        <div className="menu-rodape">
          <span className="nome">{usuario.nome}</span>
          <span className="login">{usuario.login}</span>
          <button type="button" className="botao-link" onClick={aoSair}>Sair</button>
        </div>
      </nav>

      <main className="conteudo">
        <div className="conteudo-interno">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
