import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type EventoUsuario, type Loja, type Perfil, type Usuario, type UsuarioAdmin } from "../api";

const formatoData = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
const quando = (iso: string | null) => (iso ? formatoData.format(new Date(iso)) : "Nunca entrou");

const ROTULO_PERFIL: Record<Perfil, string> = {
  usuario: "Usuário comum",
  gerente: "Gerente de loja",
  admin: "Admin",
};
type Filtro = "todos" | Perfil;
const FILTROS: { id: Filtro; rotulo: string }[] = [
  { id: "todos", rotulo: "Todos" },
  { id: "admin", rotulo: "Admins" },
  { id: "gerente", rotulo: "Gerentes" },
  { id: "usuario", rotulo: "Usuários comuns" },
];

function EscolhaLojas({ lojas, marcadas, aoMudar }: {
  lojas: Loja[];
  marcadas: string[];
  aoMudar: (l: string[]) => void;
}) {
  return (
    <fieldset className="escolha-lojas">
      <legend>Lojas do gerente</legend>
      {lojas.map((l) => (
        <label key={l.id} className="opcao">
          <input type="checkbox" checked={marcadas.includes(l.id)}
            onChange={(e) => aoMudar(e.target.checked ? [...marcadas, l.id] : marcadas.filter((x) => x !== l.id))} />
          {l.nome}
        </label>
      ))}
    </fieldset>
  );
}

export default function Usuarios({ eu }: { eu: Usuario }) {
  const [usuarios, setUsuarios] = useState<UsuarioAdmin[]>([]);
  const [historico, setHistorico] = useState<EventoUsuario[]>([]);
  const [lojas, setLojas] = useState<Loja[]>([]);
  const [busca, setBusca] = useState("");
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [novo, setNovo] = useState<{ email: string; perfil: Perfil; lojas: string[] }>({ email: "", perfil: "usuario", lojas: [] });
  const [editando, setEditando] = useState<{ id: number; lojas: string[] } | null>(null);
  const [aviso, setAviso] = useState<{ tipo: "ok" | "erro"; texto: string } | null>(null);
  const [ocupado, setOcupado] = useState<number | "novo" | null>(null);

  const nomeLoja = (id: string) => lojas.find((l) => l.id === id)?.nome ?? id;

  const carregar = useCallback(async () => {
    const [u, h] = await Promise.all([api.usuarios(), api.historicoUsuarios()]);
    setUsuarios(u);
    setHistorico(h);
  }, []);

  useEffect(() => {
    api.lojas().then(setLojas).catch(() => undefined);
    carregar().catch((e: Error) => setAviso({ tipo: "erro", texto: e.message }));
  }, [carregar]);

  // a mensagem some sozinha depois de alguns segundos
  useEffect(() => {
    if (!aviso) return;
    const t = window.setTimeout(() => setAviso(null), aviso.tipo === "erro" ? 7000 : 4000);
    return () => window.clearTimeout(t);
  }, [aviso]);

  const executar = async (alvo: number | "novo", acao: () => Promise<string>) => {
    setOcupado(alvo);
    try {
      setAviso({ tipo: "ok", texto: await acao() });
      await carregar();
    } catch (err) {
      setAviso({ tipo: "erro", texto: (err as Error).message });
    } finally {
      setOcupado(null);
    }
  };

  const cadastrar = (e: FormEvent) => {
    e.preventDefault();
    if (novo.perfil === "gerente" && novo.lojas.length === 0) {
      setAviso({ tipo: "erro", texto: "Escolha pelo menos uma loja para o gerente." });
      return;
    }
    void executar("novo", async () => {
      const u = await api.cadastrarUsuario(novo.email.trim(), novo.perfil, novo.perfil === "gerente" ? novo.lojas : []);
      setNovo({ email: "", perfil: "usuario", lojas: [] });
      return `${u.login} cadastrado como ${ROTULO_PERFIL[u.perfil].toLowerCase()}. Vale a partir do próximo login.`;
    });
  };

  const mudarPerfil = (u: UsuarioAdmin, perfil: Perfil, lojasNovas: string[] = []) =>
    executar(u.id, async () => {
      const r = await api.mudarPerfil(u.id, perfil, lojasNovas);
      setEditando(null);
      return `${r.nome} agora é ${ROTULO_PERFIL[r.perfil].toLowerCase()}. Vale a partir do próximo login.`;
    });

  const escolherPerfil = (u: UsuarioAdmin, perfil: Perfil) => {
    if (perfil === "gerente") setEditando({ id: u.id, lojas: u.lojas });
    else {
      setEditando(null);
      void mudarPerfil(u, perfil);
    }
  };

  const contagem = (f: Filtro) => (f === "todos" ? usuarios.length : usuarios.filter((u) => u.perfil === f).length);
  const termo = busca.trim().toLowerCase();
  const visiveis = usuarios.filter(
    (u) =>
      (filtro === "todos" || u.perfil === filtro) &&
      (!termo || `${u.nome} ${u.login} ${u.email ?? ""}`.toLowerCase().includes(termo)),
  );

  const textoEvento = (h: EventoUsuario) => {
    const perfil = ROTULO_PERFIL[h.perfil].toLowerCase();
    const comLojas = h.lojas.length ? ` (${h.lojas.map(nomeLoja).join(", ")})` : "";
    return h.acao === "cadastrou" ? `cadastrou como ${perfil}${comLojas}` : `definiu como ${perfil}${comLojas}`;
  };

  return (
    <>
      <section className="cartao cartao-destaque">
        <h1>Usuários</h1>
      </section>

      {aviso && (
        <p role="status" className={`aviso aviso-flutuante ${aviso.tipo === "erro" ? "aviso-erro-caixa" : "aviso-ok"}`}>
          {aviso.texto}
          <button type="button" className="fechar-aviso" aria-label="Fechar aviso" onClick={() => setAviso(null)}>✕</button>
        </p>
      )}

      <section className="cartao">
        <h2>Adicionar por e-mail</h2>
        <p className="legenda" style={{ margin: 0 }}>
          Cadastre antes do primeiro acesso. Quando a pessoa entrar com esse e-mail, já terá o perfil definido.
        </p>
        <form className="linha-form" onSubmit={cadastrar}>
          <label className="campo" style={{ flex: "1 1 280px" }}>
            E-mail
            <input type="email" required value={novo.email} placeholder="nome@shoulder.com.br"
              onChange={(e) => setNovo({ ...novo, email: e.target.value })} />
          </label>
          <label className="campo" style={{ flex: "0 1 200px" }}>
            Perfil
            <select value={novo.perfil} onChange={(e) => setNovo({ ...novo, perfil: e.target.value as Perfil })}>
              <option value="usuario">Usuário comum</option>
              <option value="gerente">Gerente de loja</option>
              <option value="admin">Admin</option>
            </select>
          </label>
          <button type="submit" className="botao" disabled={ocupado === "novo"}>Adicionar</button>
        </form>
        {novo.perfil === "gerente" && (
          <EscolhaLojas lojas={lojas} marcadas={novo.lojas} aoMudar={(l) => setNovo({ ...novo, lojas: l })} />
        )}
      </section>

      <section className="cartao">
        <div className="cabecalho-cartao">
          <h2>Usuários</h2>
          <span className="legenda">{usuarios.length} no total</span>
        </div>
        <div className="filtros" role="group" aria-label="Filtrar por perfil">
          {FILTROS.map((f) => (
            <button key={f.id} type="button" aria-pressed={filtro === f.id}
              className={filtro === f.id ? "filtro ativo" : "filtro"} onClick={() => setFiltro(f.id)}>
              {f.rotulo} <span className="contagem">{contagem(f.id)}</span>
            </button>
          ))}
        </div>
        <label className="campo">
          <span className="visualmente-oculto">Buscar usuário</span>
          <input type="search" placeholder="Buscar por nome ou e-mail" value={busca}
            onChange={(e) => setBusca(e.target.value)} />
        </label>

        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr>
                <th scope="col">Usuário</th>
                <th scope="col">Último acesso</th>
                <th scope="col">Perfil</th>
                <th scope="col">Lojas</th>
              </tr>
            </thead>
            <tbody>
              {visiveis.map((u) => {
                const emEdicao = editando?.id === u.id;
                return (
                  <tr key={u.id}>
                    <td>
                      <strong>{u.nome}</strong>
                      {u.login === eu.login && <span className="legenda"> (você)</span>}
                      <div className="legenda">{u.email ?? u.login}</div>
                    </td>
                    <td className="legenda">{quando(u.ultimo_login_em)}</td>
                    <td>
                      {u.admin_pelo_grupo ? (
                        <>
                          <span className="etiqueta-perfil perfil-admin">Admin</span>
                          <div className="legenda">pelo grupo do AD</div>
                        </>
                      ) : (
                        <select aria-label={`Perfil de ${u.nome}`} className="seletor-perfil"
                          value={emEdicao ? "gerente" : u.perfil_marcado} disabled={ocupado === u.id}
                          onChange={(e) => escolherPerfil(u, e.target.value as Perfil)}>
                          <option value="usuario">Usuário comum</option>
                          <option value="gerente">Gerente de loja</option>
                          <option value="admin">Admin</option>
                        </select>
                      )}
                    </td>
                    <td>
                      {emEdicao ? (
                        <div className="editar-lojas">
                          <EscolhaLojas lojas={lojas} marcadas={editando.lojas}
                            aoMudar={(l) => setEditando({ id: u.id, lojas: l })} />
                          <div className="acoes">
                            <button type="button" className="botao botao-pequeno" disabled={!editando.lojas.length || ocupado === u.id}
                              onClick={() => mudarPerfil(u, "gerente", editando.lojas)}>
                              Salvar
                            </button>
                            <button type="button" className="botao-link" onClick={() => setEditando(null)}>Cancelar</button>
                          </div>
                        </div>
                      ) : u.perfil === "gerente" ? (
                        <div className="lojas-usuario">
                          {u.lojas.map((l) => <span key={l} className="chip">{nomeLoja(l)}</span>)}
                          <button type="button" className="botao-link" onClick={() => setEditando({ id: u.id, lojas: u.lojas })}>
                            Editar
                          </button>
                        </div>
                      ) : (
                        <span className="legenda">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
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
                <span><strong>{h.por}</strong> {textoEvento(h)}: <strong>{h.alvo}</strong></span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
