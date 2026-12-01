import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type AreaAdmin } from "../api";

export default function Admin() {
  const [areas, setAreas] = useState<AreaAdmin[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    // A API confere se a pessoa é DEV; sem permissão, responde 403.
    api.adminAreas().then(setAreas).catch((e: Error) => setErro(e.message));
  }, []);

  return (
    <>
      <section className="cartao cartao-destaque">
        <h1>Administração</h1>
        <p className="rotulo" style={{ margin: 0 }}>
          Área restrita aos desenvolvedores. Aqui se criam processos, liberam procedures e
          tratam automações com erro.
        </p>
      </section>

      {erro && <p className="aviso-erro">{erro}</p>}

      <div className="grade-areas">
        {areas?.map((a) => (
          <section key={a.id} className="cartao area">
            <h2>{a.titulo}</h2>
            <p>{a.descricao}</p>
            {a.disponivel ? (
              <Link to={`/admin/${a.id}`} className="botao botao-secundario">Abrir</Link>
            ) : (
              <span className="fase">Chega na Fase {a.fase}</span>
            )}
          </section>
        ))}
      </div>
    </>
  );
}
