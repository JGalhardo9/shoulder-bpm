import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type EventoUsuario, type Usuario, type UsuarioAdmin } from "../api";

const formatoData = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });

function quando(iso: string | null) {
  return iso ? formatoData.format(new Date(iso)) : "Nunca entrou";
}

export default function Usuarios({ eu }: { eu: Usuario }) {
  const [usuarios, setUsuarios] = useState<UsuarioAdmin[]>([]);
  const [historico, setHistorico] = useState<EventoUsuario[]>([]);
  const [busca, setBusca] = useState("");
  const [email, setEmail] = useState("");
  const [novoAdmin, setNovoAdmin] = useState(true);
  const [aviso, setAviso] = useState<{ tipo: "ok" | "erro"; texto: string } | null>(null);
  const [ocupado, setOcupado] = useState<number | "novo" | null>(null);

  const carregar = useCallback(async () => {
    const [u, h] = await Promise.all([api.usuarios(), api.historicoUsuarios()]);
    setUsuarios(u);
    setHistorico(h);
  }, []);

  useEffect(() => {
    carregar().catch((e: Error) => setAviso({ tipo: "erro", texto: e.message }));
  }, [carregar]);

  const cadastrar = async (e: FormEvent) => {
    e.preventDefault();
    setOcupado("novo");
    try {
      const u = await api.cadastrarUsuario(email.trim(), novoAdmin);
      setAviso({
        tipo: "ok",
        texto: `${u.login} cadastrado${novoAdmin ? " como admin" : ""}. Vale a partir do próximo login.`,
      });
      setEmail("");
      await carregar();
    } catch (err) {
      setAviso({ tipo: "erro", texto: (err as Error).message });
    } finally {
      setOcupado(null);
    }
  };

  const alternar = async (u: UsuarioAdmin) => {
    setOcupado(u.id);
    try {
      await api.mudarAdmin(u.id, !u.admin_marcado);
      setAviso({
        tipo: "ok",
        texto: `${u.nome} ${u.admin_marcado ? "não é mais admin" : "agora é admin"}. Vale a partir do próximo login.`,
      });
      await carregar();
    } catch (err) {
      setAviso({ tipo: "erro", texto: (err as Error).message });
    } finally {
      setOcupado(null);
    }
  };

  const termo = busca.trim().toLowerCase();
  const visiveis = usuarios.filter(
    (u) => !termo || `${u.nome} ${u.login} ${u.email ?? ""}`.toLowerCase().includes(termo),
  );
  const totalAdmins = usuarios.filter((u) => u.eh_admin).length;

  return (
    <>
      <section className="cartao cartao-destaque">
        <h1>Usuários</h1>
        <p className="rotulo" style={{ margin: 0 }}>
          Quem usa o sistema e quem pode entrar na Administração. É admin quem está no grupo do AD
          dos desenvolvedores ou quem for marcado aqui.
        </p>
      </section>

      {aviso && (
        <p role="status" className={aviso.tipo === "erro" ? "aviso aviso-erro-caixa" : "aviso aviso-ok"}>
          {aviso.texto}
        </p>
      )}

      <section className="cartao">
        <h2>Adicionar por e-mail</h2>
        <p className="legenda" style={{ margin: 0 }}>
          Cadastre antes do primeiro acesso. Quando a pessoa entrar com esse e-mail, já terá a
          permissão definida.
        </p>
        <form className="linha-form" onSubmit={cadastrar}>
          <label className="campo" style={{ flex: "1 1 280px" }}>
            E-mail
            <input type="email" required value={email} placeholder="nome@shoulder.com.br"
              onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label className="marcador">
            <input type="checkbox" checked={novoAdmin} onChange={(e) => setNovoAdmin(e.target.checked)} />
            Admin
          </label>
          <button type="submit" className="botao" disabled={ocupado === "novo"}>Adicionar</button>
        </form>
      </section>

      <section className="cartao">
        <div className="cabecalho-cartao">
          <h2>Pessoas</h2>
          <span className="legenda">
            {usuarios.length} no total · {totalAdmins} admin{totalAdmins === 1 ? "" : "s"}
          </span>
        </div>
        <label className="campo">
          <span className="visualmente-oculto">Buscar pessoa</span>
          <input type="search" placeholder="Buscar por nome ou e-mail" value={busca}
            onChange={(e) => setBusca(e.target.value)} />
        </label>

        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th scope="col">Pessoa</th>
                <th scope="col">Último acesso</th>
                <th scope="col">Acesso</th>
                <th scope="col"><span className="visualmente-oculto">Ação</span></th>
              </tr>
            </thead>
            <tbody>
              {visiveis.map((u) => (
                <tr key={u.id}>
                  <td>
                    <strong>{u.nome}</strong>
                    {u.login === eu.login && <span className="legenda"> (você)</span>}
                    <div className="legenda">{u.email ?? u.login}</div>
                  </td>
                  <td className="legenda">{quando(u.ultimo_login_em)}</td>
                  <td>
                    {u.eh_admin ? <span className="etiqueta-dev">ADMIN</span> : <span className="legenda">Usuário</span>}
                    {u.admin_pelo_grupo && <div className="legenda">pelo grupo do AD</div>}
                  </td>
                  <td style={{ textAlign: "right" }}>
                    {u.admin_pelo_grupo && !u.admin_marcado ? (
                      <span className="legenda">Gerido no AD</span>
                    ) : (
                      <button type="button" className="botao botao-secundario botao-pequeno"
                        disabled={ocupado === u.id} onClick={() => alternar(u)}>
                        {u.admin_marcado ? "Tirar admin" : "Tornar admin"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {visiveis.length === 0 && (
                <tr><td colSpan={4} className="legenda">Ninguém encontrado.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="cartao">
        <h2>Histórico</h2>
        {historico.length === 0 ? (
          <div className="vazio">Nenhuma mudança de acesso ainda.</div>
        ) : (
          <ul className="lista-historico">
            {historico.map((h, i) => (
              <li key={i}>
                <span className="legenda">{quando(h.em)}</span>
                <span><strong>{h.por}</strong> {h.acao} <strong>{h.alvo}</strong></span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
