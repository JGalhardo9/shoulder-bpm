import { useEffect, useState } from "react";
import { api, type Campo, type OpcaoLista, type RespostaConsulta } from "../api";
import { regraQueBate, type Respostas } from "./condicoes";
import { Anexos, Tabela } from "./Tabela";

interface Props {
  codigo: string;
  campo: Campo;
  respostas: Respostas;
  erro?: string;
  aoMudar: (id: string, valor: unknown, extras?: Record<string, unknown>) => void;
  aoRotulo?: (id: string, rotulo: string) => void;
  /** Pré-visualização: busca as opções de uma lista ainda não publicada. */
  buscarOpcoes?: BuscarOpcoes;
  /** Pré-visualização: roda o botão de consulta de um campo ainda não publicado. */
  buscarConsulta?: BuscarConsulta;
}

export type BuscarConsulta = (campo: Campo, valores: Record<string, string>) => Promise<RespostaConsulta>;

export type BuscarOpcoes = (campo: Campo, valores: Record<string, string>) => Promise<OpcaoLista[]>;

function formatarData(iso: unknown) {
  if (typeof iso !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return String(iso ?? "");
  const [a, m, d] = iso.split("-");
  return `${d}/${m}/${a}`;
}

/** Valores dos campos de que a lista depende, no formato que a API espera. */
function dependencias(campo: Campo, r: Respostas): Record<string, string> | null {
  const valores: Record<string, string> = {};
  for (const idCampo of Object.values(campo.lista?.parametros ?? {})) {
    const v = r[idCampo];
    if (v === undefined || v === null || v === "") return null;
    valores[idCampo] = String(v);
  }
  return valores;
}

function Lista({ codigo, campo, respostas, aoMudar, aoRotulo, buscarOpcoes, idInput, descricao }: Props & {
  idInput: string;
  descricao?: string;
}) {
  const [opcoes, setOpcoes] = useState<OpcaoLista[]>([]);
  const [carregando, setCarregando] = useState(false);
  const deps = dependencias(campo, respostas);
  const chave = JSON.stringify(deps);
  const valor = respostas[campo.id];

  useEffect(() => {
    if (deps === null) {
      setOpcoes([]);
      return;
    }
    let vivo = true;
    setCarregando(true);
    (buscarOpcoes ? buscarOpcoes(campo, deps) : api.opcoes(codigo, campo.id, deps))
      .then((o) => {
        if (!vivo) return;
        setOpcoes(o);
        // a escolha anterior não existe mais (mudou a filial, por exemplo): limpa
        if (valor && !o.some((x) => x.valor === valor)) aoMudar(campo.id, "", {});
      })
      .finally(() => vivo && setCarregando(false));
    return () => {
      vivo = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [codigo, campo.id, chave]);

  useEffect(() => {
    const rotulo = opcoes.find((o) => o.valor === valor)?.rotulo;
    if (rotulo) aoRotulo?.(campo.id, rotulo);
  }, [opcoes, valor, campo.id, aoRotulo]);

  const aguardando = deps === null;
  return (
    <select
      id={idInput}
      value={String(valor ?? "")}
      disabled={aguardando || carregando}
      aria-describedby={descricao}
      onChange={(e) => {
        const escolhida = opcoes.find((o) => o.valor === e.target.value);
        aoMudar(campo.id, e.target.value, escolhida?.extras ?? {});
      }}
    >
      <option value="">
        {aguardando ? "Preencha o campo anterior primeiro" : carregando ? "Carregando…" : "Selecione"}
      </option>
      {opcoes.map((o) => (
        <option key={o.valor} value={o.valor}>{o.rotulo}</option>
      ))}
    </select>
  );
}

/** Botão que chama a procedure de consulta e preenche outros campos com a resposta. */
function Consulta({ codigo, campo, respostas, aoMudar, buscarConsulta, classe }: Props & { classe: string }) {
  const [estado, setEstado] = useState<"" | "buscando" | "achou" | "nada" | "falta" | "erro">("");
  const consultar = async () => {
    const deps = dependencias(campo, respostas);
    if (deps === null) return setEstado("falta");
    setEstado("buscando");
    try {
      const r = await (buscarConsulta ? buscarConsulta(campo, deps) : api.consulta(codigo, campo.id, deps));
      aoMudar(campo.id, "", r.encontrado ? r.valores : {}); // não achou: limpa o que ela preenche
      setEstado(r.encontrado ? "achou" : "nada");
    } catch {
      setEstado("erro");
    }
  };
  const msg = {
    "": null, buscando: "Consultando…", achou: "Encontrado. Os campos foram preenchidos.",
    nada: "Nada encontrado com esses dados.", falta: "Preencha os campos de que a consulta depende.",
    erro: "Não foi possível consultar agora. Tente de novo.",
  }[estado];
  return (
    <div className={`${classe} consulta`}>
      <span className="rotulo-consulta" aria-hidden="true">&nbsp;</span>
      <button type="button" className="botao botao-secundario" disabled={estado === "buscando"} onClick={consultar}>
        {campo.rotulo}
      </button>
      {msg && <span className={`legenda${estado === "nada" || estado === "erro" || estado === "falta" ? " erro-consulta" : ""}`} role="status">{msg}</span>}
      {campo.ajuda && !msg && <span className="legenda">{campo.ajuda}</span>}
    </div>
  );
}

export default function CampoFormulario(props: Props) {
  const { campo, respostas, erro, aoMudar } = props;
  const idInput = `campo-${campo.id}`;
  const idAjuda = campo.ajuda ? `${idInput}-ajuda` : undefined;
  const idErro = erro ? `${idInput}-erro` : undefined;
  const descricao = [idAjuda, idErro].filter(Boolean).join(" ") || undefined;
  const valor = respostas[campo.id];
  const classe = `campo-form largura-${campo.largura}${erro ? " com-erro" : ""}`;

  if (campo.tipo === "consulta") return <Consulta {...props} classe={classe} />;

  if (campo.tipo === "informativo") {
    return (
      <div className={`${classe} informativo`}>
        <strong>{campo.rotulo}</strong>
        <p>{campo.texto}</p>
      </div>
    );
  }

  const rotulo = (
    <>
      {campo.rotulo}
      {campo.obrigatorio && !campo.somenteLeitura && <span className="obrigatorio" aria-hidden="true"> *</span>}
      {campo.obrigatorio && !campo.somenteLeitura && <span className="visualmente-oculto"> (obrigatório)</span>}
    </>
  );
  const rodape = (
    <>
      {campo.ajuda && <span id={idAjuda} className="ajuda">{campo.ajuda}</span>}
      {erro && <span id={idErro} className="erro-campo">{erro}</span>}
    </>
  );

  if (campo.tipo === "escolha_unica" || campo.tipo === "escolha_multipla") {
    const multipla = campo.tipo === "escolha_multipla";
    const marcados = multipla ? ((valor as string[]) ?? []) : [];
    // valor automático: com uma regra atendida, só a opção escolhida por ela aparece
    const regra = multipla ? undefined : regraQueBate(campo, respostas);
    const opcoes = regra ? campo.opcoes.filter((o) => o.valor === regra.valor) : campo.opcoes;
    return (
      <fieldset className={classe} aria-describedby={descricao}>
        <legend>{rotulo}</legend>
        <div className="opcoes">
          {opcoes.map((o) => (
            <label key={o.valor} className="opcao">
              <input
                type={multipla ? "checkbox" : "radio"}
                name={idInput}
                value={o.valor}
                disabled={campo.somenteLeitura}
                checked={multipla ? marcados.includes(o.valor) : valor === o.valor}
                onChange={(e) =>
                  aoMudar(
                    campo.id,
                    multipla
                      ? e.target.checked
                        ? [...marcados, o.valor]
                        : marcados.filter((x) => x !== o.valor)
                      : o.valor,
                  )
                }
              />
              {o.rotulo}
            </label>
          ))}
        </div>
        {rodape}
      </fieldset>
    );
  }

  let controle;
  if (campo.somenteLeitura) {
    controle = (
      <input id={idInput} readOnly aria-describedby={descricao}
        value={campo.tipo === "data" ? formatarData(valor) : String(valor ?? "")} />
    );
  } else if (campo.tipo === "lista") {
    controle = <Lista {...props} idInput={idInput} descricao={descricao} />;
  } else if (campo.tipo === "texto_longo") {
    controle = (
      <textarea id={idInput} rows={3} value={String(valor ?? "")} aria-describedby={descricao}
        onChange={(e) => aoMudar(campo.id, e.target.value)} />
    );
  } else if (campo.tipo === "tabela") {
    controle = (
      <Tabela codigo={props.codigo} campo={campo} respostas={respostas} descricao={descricao}
        buscarOpcoes={props.buscarOpcoes} aoMudar={(v) => aoMudar(campo.id, v)} />
    );
  } else if (campo.tipo === "anexo") {
    controle = (
      <Anexos id={idInput} valor={valor} descricao={descricao} aoMudar={(v) => aoMudar(campo.id, v)} />
    );
  } else {
    controle = (
      <input
        id={idInput}
        type={campo.tipo === "numero" ? "number" : campo.tipo === "data" ? "date" : "text"}
        value={String(valor ?? "")}
        aria-describedby={descricao}
        aria-invalid={Boolean(erro)}
        onChange={(e) => aoMudar(campo.id, e.target.value)}
        {...(campo.tipo === "numero" && {
          inputMode: "decimal" as const,
          // número só se digita: a rodinha do mouse e as setas do teclado não mudam o valor
          onWheel: (e: React.WheelEvent<HTMLInputElement>) => e.currentTarget.blur(),
          onKeyDown: (e: React.KeyboardEvent<HTMLInputElement>) => {
            if (e.key === "ArrowUp" || e.key === "ArrowDown") e.preventDefault();
          },
        })}
      />
    );
  }

  return (
    <div className={classe}>
      <label htmlFor={idInput}>{rotulo}</label>
      {controle}
      {rodape}
    </div>
  );
}
