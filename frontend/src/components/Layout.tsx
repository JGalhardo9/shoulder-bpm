import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import type { Usuario } from "../api";

function Marca() {
  return (
    <Link to="/" className="marca" aria-label="Processos Shoulder, ir para o Início">
      <img src="/marca/logo-taffy.png" alt="shoulder" />
      <span className="marca-sistema">Processos</span>
    </Link>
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

        {usuario.eh_dev && (
          <>
            <div className="menu-secao">Administração</div>
            <NavLink to="/admin" end className={classe}>Painel</NavLink>
            <NavLink to="/admin/construtor" className={classe}>Construtor de processos</NavLink>
            <NavLink to="/admin/catalogo" className={classe}>Fontes de dados</NavLink>
            <NavLink to="/admin/atencao" className={classe}>Fila de atenção</NavLink>
          </>
        )}

        <div className="menu-rodape">
          <span className="nome">{usuario.nome}</span>
          <span className="login">{usuario.login}</span>
          {usuario.eh_dev && <span className="etiqueta-dev">DEV</span>}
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
