import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type EventoUsuario, type Loja, type Perfil, type Usuario, type UsuarioAdmin } from "../api";

const formatoData = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
const quando = (iso: string | null) => (iso ? formatoData.format(new Date(iso)) : "Nunca entrou");

const ROTULO_PERFIL: Record<Perfil, string> = {
  usuario: "Usuário comum",
  gerente: "Gerente",
  admin: "Admin",
};
type Filtro = "todos" | Perfil;
const FILTROS: { id: Filtro; rotulo: string }[] = [
  { id: "todos", rotulo: "Todos" },
  { id: "admin", rotulo: "Admins" },
  { id: "gerente", rotulo: "Gerentes" },
  { id: "usuario", rotulo: "Usuários comuns" },
];

type Cobertura = { marcas: string[]; lojas: string[] };

/** Marcas inteiras (Shoulder, Haight, Oriba) + lojas avulsas com busca. */
function EscolhaCobertura({ lojas, valor, aoMudar }: {
  lojas: Loja[];
  valor: Cobertura;
  aoMudar: (c: Cobertura) => void;
}) {
  const [busca, setBusca] = useState("");
  const marcas = [...new Set(lojas.map((l) => l.marca))];
  const cobertas = new Set(lojas.filter((l) => valor.marcas.includes(l.marca)).map((l) => l.id));
  const termo = busca.trim().toLowerCase();
  const achadas = termo
    ? lojas.filter((l) => !cobertas.has(l.id) && !valor.lojas.includes(l.id) && l.nome.toLowerCase().includes(termo)).slice(0, 8)
    : [];
  const total = new Set([...cobertas, ...valor.lojas]).size;

  const alternarMarca = (m: string, marcada: boolean) => {
    const novasMarcas = marcada ? [...valor.marcas, m] : valor.marcas.filter((x) => x !== m);
    // loja avulsa de marca que passou a ser inteira sai da lista
    const daMarca = new Set(lojas.filter((l) => l.marca === m).map((l) => l.id));
    aoMudar({ marcas: novasMarcas, lojas: marcada ? valor.lojas.filter((x) => !daMarca.has(x)) : valor.lojas });
  };

  return (
    <div className="cobertura">
      <fieldset className="escolha-lojas">
        <legend>Marcas (todas as lojas)</legend>
        {marcas.map((m) => (
          <label key={m} className="opcao">
            <input type="checkbox" checked={valor.marcas.includes(m)} onChange={(e) => alternarMarca(m, e.target.checked)} />
            {m} <span className="legenda">({lojas.filter((l) => l.marca === m).length} lojas)</span>
          </label>
        ))}
      </fieldset>
      <div className="lojas-avulsas">
        <label className="campo">
          Lojas avulsas
          <input type="search" placeholder="Buscar loja…" value={busca} onChange={(e) => setBusca(e.target.value)} />
        </label>
        {achadas.length > 0 && (
          <ul className="resultado-busca">
            {achadas.map((l) => (
              <li key={l.id}>
                <button type="button" onClick={() => { aoMudar({ ...valor, lojas: [...valor.lojas, l.id] }); setBusca(""); }}>
                  + {l.nome}
                </button>
              </li>
            ))}
          </ul>
        )}
        {valor.lojas.length > 0 && (
          <div className="lojas-usuario">
            {valor.lojas.map((id) => (
              <span key={id} className="chip">
                {lojas.find((l) => l.id === id)?.nome ?? id}
                <button type="button" aria-label="Remover loja" onClick={() => aoMudar({ ...valor, lojas: valor.lojas.filter((x) => x !== id) })}>✕</button>
              </span>
            ))}
          </div>
        )}
      </div>
      <span className="legenda">{total} loja{total === 1 ? "" : "s"} no total</span>
    </div>
  );
}

export default function Usuarios({ eu }: { eu: Usuario }) {
  const [usuarios, setUsuarios] = useState<UsuarioAdmin[]>([]);
  const [historico, setHistorico] = useState<EventoUsuario[]>([]);
  const [lojas, setLojas] = useState<Loja[]>([]);
  const [busca, setBusca] = useState("");
  const [filtro, setFiltro] = useState<Filtro>("todos");
  const [novo, setNovo] = useState<{ email: string; perfil: Perfil } & Cobertura>({ email: "", perfil: "usuario", marcas: [], lojas: [] });
  const [editando, setEditando] = useState<({ id: number } & Cobertura) | null>(null);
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

  const vazia = (c: Cobertura) => c.marcas.length === 0 && c.lojas.length === 0;

  const cadastrar = (e: FormEvent) => {
    e.preventDefault();
    if (novo.perfil === "gerente" && vazia(novo)) {
      setAviso({ tipo: "erro", texto: "Escolha pelo menos uma marca ou loja para o gerente." });
      return;
    }
    void executar("novo", async () => {
      const ger = novo.perfil === "gerente";
      const u = await api.cadastrarUsuario(novo.email.trim(), novo.perfil, ger ? novo.marcas : [], ger ? novo.lojas : []);
      setNovo({ email: "", perfil: "usuario", marcas: [], lojas: [] });
      return `${u.login} cadastrado como ${ROTULO_PERFIL[u.perfil].toLowerCase()}. Vale a partir do próximo login.`;
    });
  };

  const mudarPerfil = (u: UsuarioAdmin, perfil: Perfil, c: Cobertura = { marcas: [], lojas: [] }) =>
    executar(u.id, async () => {
      const r = await api.mudarPerfil(u.id, perfil, c.marcas, c.lojas);
      setEditando(null);
      return `${r.nome} agora é ${ROTULO_PERFIL[r.perfil].toLowerCase()}. Vale a partir do próximo login.`;
    });

  const escolherPerfil = (u: UsuarioAdmin, perfil: Perfil) => {
    if (perfil === "gerente") setEditando({ id: u.id, marcas: u.marcas, lojas: u.lojas });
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

  const textoCobertura = (marcas: string[], ids: string[]) =>
    [...marcas.map((m) => `${m} (todas)`), ...ids.map(nomeLoja)].join(", ");

  const textoEvento = (h: EventoUsuario) => {
    const perfil = ROTULO_PERFIL[h.perfil].toLowerCase();
    const cob = h.marcas.length || h.lojas.length ? ` (${textoCobertura(h.marcas, h.lojas)})` : "";
    return `${h.acao === "cadastrou" ? "cadastrou como" : "definiu como"} ${perfil}${cob}`;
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
        <form className="linha-form" onSubmit={cadastrar}>
          <label className="campo" style={{ flex: "1 1 280px" }}>
            E-mail
            <input type="email" required value={novo.email} placeholder="nome@shoulder.com.br"
              onChange={(e) => setNovo({ ...novo, email: e.target.value })} />
          </label>
          <label className="campo" style={{ flex: "0 1 200px" }}>
            Função
            <select value={novo.perfil} onChange={(e) => setNovo({ ...novo, perfil: e.target.value as Perfil })}>
              <option value="usuario">Usuário comum</option>
              <option value="gerente">Gerente</option>
              <option value="admin">Admin</option>
            </select>
          </label>
          <button type="submit" className="botao" disabled={ocupado === "novo"}>Adicionar</button>
        </form>
        {novo.perfil === "gerente" && (
          <EscolhaCobertura lojas={lojas} valor={novo} aoMudar={(c) => setNovo({ ...novo, ...c })} />
        )}
      </section>

      <section className="cartao">
        <div className="cabecalho-cartao">
          <h2>Usuários</h2>
          <span className="legenda">{usuarios.length} no total</span>
        </div>
        <div className="filtros" role="group" aria-label="Filtrar por função">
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
                <th scope="col">Função</th>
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
                        <select aria-label={`Função de ${u.nome}`} className="seletor-perfil"
                          value={emEdicao ? "gerente" : u.perfil_marcado} disabled={ocupado === u.id}
                          onChange={(e) => escolherPerfil(u, e.target.value as Perfil)}>
                          <option value="usuario">Usuário comum</option>
                          <option value="gerente">Gerente</option>
                          <option value="admin">Admin</option>
                        </select>
                      )}
                    </td>
                    <td className="celula-lojas">
                      {emEdicao ? (
                        <div className="editar-lojas">
                          <EscolhaCobertura lojas={lojas} valor={editando}
                            aoMudar={(c) => setEditando({ id: u.id, ...c })} />
                          <div className="acoes">
                            <button type="button" className="botao botao-pequeno" disabled={vazia(editando) || ocupado === u.id}
                              onClick={() => mudarPerfil(u, "gerente", editando)}>
                              Salvar
                            </button>
                            <button type="button" className="botao-link" onClick={() => setEditando(null)}>Cancelar</button>
                          </div>
                        </div>
                      ) : u.perfil === "gerente" ? (
                        <div className="lojas-usuario">
                          {u.marcas.map((m) => <span key={m} className="chip chip-marca">{m} · todas</span>)}
                          {u.lojas.map((l) => <span key={l} className="chip">{nomeLoja(l)}</span>)}
                          <span className="legenda">{u.total_lojas} lojas</span>
                          <button type="button" className="botao-link"
                            onClick={() => setEditando({ id: u.id, marcas: u.marcas, lojas: u.lojas })}>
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
