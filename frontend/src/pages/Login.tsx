import { useEffect, useState, type FormEvent } from "react";
import { api, type ConfigLogin, type Usuario } from "../api";
import { Marca } from "../components/Marca";

interface Props {
  erroInicial: string | null;
  aoEntrar: (u: Usuario) => void;
}

export default function Login({ erroInicial, aoEntrar }: Props) {
  const [config, setConfig] = useState<ConfigLogin | null>(null);
  const [erro, setErro] = useState<string | null>(erroInicial);
  const [login, setLogin] = useState("");

  useEffect(() => {
    api.configLogin().then(setConfig).catch(() => setErro("Servidor indisponível."));
  }, []);

  const entrarDev = async (e: FormEvent) => {
    e.preventDefault();
    try {
      aoEntrar(await api.devLogin(login));
    } catch (err) {
      setErro((err as Error).message);
    }
  };

  return (
    <main className="login-pagina">
      <section className="cartao cartao-destaque login-cartao">
        <Marca className="login-logo" />
        <h1>Processos</h1>
        <p className="rotulo" style={{ margin: 0 }}>Entre com sua conta da empresa.</p>
        {erro && <p className="aviso-erro">{erro}</p>}

        {config?.okta && (
          <a className="botao botao-grande" href="/auth/login">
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
              <input required autoFocus autoComplete="username" value={login}
                onChange={(e) => setLogin(e.target.value)} />
            </label>
            <button type="submit" className="botao">Entrar</button>
          </form>
        )}
      </section>
    </main>
  );
}
