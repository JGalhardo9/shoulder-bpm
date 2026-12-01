import { useEffect, useState, type FormEvent } from "react";
import { api, type ConfigLogin, type Usuario } from "../api";

interface Props {
  erroInicial: string | null;
  aoEntrar: (u: Usuario) => void;
}

export default function Login({ erroInicial, aoEntrar }: Props) {
  const [config, setConfig] = useState<ConfigLogin | null>(null);
  const [erro, setErro] = useState<string | null>(erroInicial);
  const [login, setLogin] = useState("");
  const [nome, setNome] = useState("");
  const [ti, setTi] = useState(true);

  useEffect(() => {
    api.configLogin().then(setConfig).catch(() => setErro("Servidor indisponível."));
  }, []);

  const entrarDev = async (e: FormEvent) => {
    e.preventDefault();
    try {
      aoEntrar(await api.devLogin(login, nome || login, ti ? ["BPM-TI"] : []));
    } catch (err) {
      setErro((err as Error).message);
    }
  };

  return (
    <main className="login-pagina">
      <section className="cartao cartao-destaque login-cartao">
        <h1>Processos</h1>
        <p className="rotulo" style={{ margin: 0 }}>Entre com sua conta da empresa.</p>
        {erro && <p className="aviso-erro">{erro}</p>}

        {config?.okta && (
          <a className="botao botao-grande" href="/auth/login"
            style={{ display: "flex", alignItems: "center", justifyContent: "center", textDecoration: "none", color: "#fff" }}>
            Entrar com Okta
          </a>
        )}
        {config && !config.okta && (
          <p className="legenda" style={{ margin: 0 }}>O login pelo Okta ainda não foi configurado.</p>
        )}

        {config?.dev_login && (
          <form onSubmit={entrarDev} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            <div className="separador" />
            <strong style={{ fontSize: 14 }}>Login de desenvolvimento</strong>
            <label className="campo">
              Login
              <input required value={login} onChange={(e) => setLogin(e.target.value)} />
            </label>
            <label className="campo">
              Nome
              <input value={nome} onChange={(e) => setNome(e.target.value)} />
            </label>
            <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 14 }}>
              <input type="checkbox" checked={ti} onChange={(e) => setTi(e.target.checked)} />
              Membro da TI (BPM-TI)
            </label>
            <button type="submit" className="botao botao-secundario">Entrar (dev)</button>
          </form>
        )}
      </section>
    </main>
  );
}
