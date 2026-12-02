import type { Condicao, Etapa, ProcedureCatalogo, Processo } from "../api";
import { ROTULO_ETAPA, ligarParametros, todosCampos } from "./util";

const OPERADORES = [
  { op: "=", rotulo: "é igual a" },
  { op: "!=", rotulo: "é diferente de" },
  { op: ">", rotulo: "é maior que" },
  { op: ">=", rotulo: "é maior ou igual a" },
  { op: "<", rotulo: "é menor que" },
  { op: "<=", rotulo: "é menor ou igual a" },
  { op: "contem", rotulo: "contém" },
  { op: "preenchido", rotulo: "está preenchido" },
  { op: "vazio", rotulo: "está vazio" },
];

interface Props {
  etapa: Etapa;
  processo: Processo;
  catalogo: ProcedureCatalogo[];
  aoMudar: (m: Partial<Etapa>) => void;
  aoRemover: () => void;
}

/** Liga cada parâmetro da procedure a um campo do formulário ou valor do sistema. */
export function LigacaoParametros({ parametros, ligados, opcoes, aoMudar }: {
  parametros: string[];
  ligados: Record<string, string>;
  opcoes: { valor: string; rotulo: string }[];
  aoMudar: (l: Record<string, string>) => void;
}) {
  if (!parametros.length) return <p className="legenda">Esta procedure não tem parâmetros.</p>;
  return (
    <div className="parametros">
      <span className="legenda">Parâmetros (ligados automaticamente ao campo mais parecido; confira):</span>
      {parametros.map((param) => (
        <label key={param} className="linha-parametro">
          <code>{param}</code>
          <select value={ligados[param] ?? ""} onChange={(e) => aoMudar({ ...ligados, [param]: e.target.value })}
            className={ligados[param] ? "" : "sem-ligacao"}>
            <option value="">— não ligado —</option>
            {opcoes.map((o) => <option key={o.valor} value={o.valor}>{o.rotulo}</option>)}
          </select>
        </label>
      ))}
    </div>
  );
}

export default function PainelEtapa({ etapa, processo, catalogo, aoMudar, aoRemover }: Props) {
  const campos = todosCampos(processo).filter((c) => c.tipo !== "informativo");
  const origens = [
    { valor: "$protocolo", rotulo: "Sistema: protocolo" },
    { valor: "$solicitante", rotulo: "Sistema: quem pediu" },
    ...campos.map((c) => ({ valor: c.id, rotulo: `Campo: ${c.rotulo}` })),
  ];
  const humana = etapa.tipo === "aprovacao" || etapa.tipo === "tarefa";
  const resp = etapa.responsavel ?? { descricao: "", procedure: null, parametros: {}, grupo: null };
  const modoResp = resp.grupo !== null && !resp.procedure ? "grupo" : "procedure";
  const procsResp = catalogo.filter((p) => p.tipo === "responsavel");
  const procsAcao = catalogo.filter((p) => p.tipo === "acao");
  const procResp = catalogo.find((p) => p.nome === resp.procedure);
  const procAcao = catalogo.find((p) => p.nome === etapa.procedure);
  const cond = (etapa.se && "campo" in etapa.se ? etapa.se : { campo: "", op: "=", valor: "" }) as {
    campo: string; op: string; valor?: unknown;
  };
  const destinos = processo.etapas.filter((e) => e.id !== etapa.id && e.tipo !== "inicio");

  return (
    <div className="painel-etapa">
      <span className="no-tipo">{ROTULO_ETAPA[etapa.tipo]}</span>
      <label className="campo">
        Nome da etapa
        <input value={etapa.titulo} onChange={(e) => aoMudar({ titulo: e.target.value })} />
      </label>

      {humana && (
        <>
          <fieldset className="grupo-campos">
            <legend>Responsável</legend>
            <label className="campo">
              Como aparece para o usuário
              <input placeholder="Ex.: Gerência Comercial" value={resp.descricao}
                onChange={(e) => aoMudar({ responsavel: { ...resp, descricao: e.target.value } })} />
            </label>
            <div className="opcoes opcoes-linha">
              <label className="opcao">
                <input type="radio" checked={modoResp === "procedure"}
                  onChange={() => aoMudar({ responsavel: { ...resp, grupo: null } })} />
                Por procedure
              </label>
              <label className="opcao">
                <input type="radio" checked={modoResp === "grupo"}
                  onChange={() => aoMudar({ responsavel: { ...resp, procedure: null, parametros: {}, grupo: resp.grupo ?? "" } })} />
                Por grupo do AD
              </label>
            </div>
            {modoResp === "procedure" ? (
              <>
                <label className="campo">
                  Procedure que diz quem é
                  <select value={resp.procedure ?? ""} onChange={(e) => {
                    const p = catalogo.find((x) => x.nome === e.target.value);
                    aoMudar({ responsavel: { ...resp, procedure: e.target.value || null,
                      parametros: p ? ligarParametros(p.parametros, campos) : {} } });
                  }}>
                    <option value="">Escolha…</option>
                    {procsResp.map((p) => <option key={p.nome} value={p.nome}>{p.nome}</option>)}
                  </select>
                </label>
                {procResp && (
                  <LigacaoParametros parametros={procResp.parametros} ligados={resp.parametros} opcoes={origens}
                    aoMudar={(l) => aoMudar({ responsavel: { ...resp, parametros: l } })} />
                )}
              </>
            ) : (
              <label className="campo">
                Grupo do AD
                <input placeholder="Ex.: RH-Aprovadores" value={resp.grupo ?? ""}
                  onChange={(e) => aoMudar({ responsavel: { ...resp, grupo: e.target.value } })} />
              </label>
            )}
          </fieldset>
          <label className="campo">
            Prazo (dias úteis)
            <input type="number" min={0} max={60} value={etapa.prazoDiasUteis ?? ""}
              onChange={(e) => aoMudar({ prazoDiasUteis: e.target.value === "" ? null : Number(e.target.value) })} />
          </label>
        </>
      )}

      {etapa.tipo === "automacao" && (
        <>
          <label className="campo">
            Procedure executada
            <select value={etapa.procedure ?? ""} onChange={(e) => {
              const p = catalogo.find((x) => x.nome === e.target.value);
              aoMudar({ procedure: e.target.value || null, parametros: p ? ligarParametros(p.parametros, campos) : {} });
            }}>
              <option value="">Escolha…</option>
              {procsAcao.map((p) => <option key={p.nome} value={p.nome}>{p.nome}</option>)}
            </select>
          </label>
          {procAcao && <p className="legenda" style={{ margin: 0 }}>{procAcao.descricao}</p>}
          {procAcao && (
            <LigacaoParametros parametros={procAcao.parametros} ligados={etapa.parametros} opcoes={origens}
              aoMudar={(l) => aoMudar({ parametros: l })} />
          )}
        </>
      )}

      {etapa.tipo === "regra" && (
        <fieldset className="grupo-campos">
          <legend>Condição</legend>
          <label className="campo">
            Se o campo
            <select value={cond.campo} onChange={(e) => aoMudar({ se: { ...cond, campo: e.target.value } as Condicao })}>
              <option value="">Escolha…</option>
              {campos.map((c) => <option key={c.id} value={c.id}>{c.rotulo}</option>)}
            </select>
          </label>
          <label className="campo">
            Operação
            <select value={cond.op} onChange={(e) => aoMudar({ se: { ...cond, op: e.target.value } as Condicao })}>
              {OPERADORES.map((o) => <option key={o.op} value={o.op}>{o.rotulo}</option>)}
            </select>
          </label>
          {!["vazio", "preenchido"].includes(cond.op) && (
            <label className="campo">
              Valor
              <input value={String(cond.valor ?? "")} onChange={(e) => {
                const bruto = e.target.value;
                const valor = bruto !== "" && !Number.isNaN(Number(bruto)) ? Number(bruto) : bruto;
                aoMudar({ se: { ...cond, valor } as Condicao });
              }} />
            </label>
          )}
          <label className="campo">
            Se sim, vai para
            <select value={etapa.entao ?? ""} onChange={(e) => aoMudar({ entao: e.target.value || null })}>
              <option value="">—</option>
              {destinos.map((d) => <option key={d.id} value={d.id}>{d.titulo}</option>)}
            </select>
          </label>
          <label className="campo">
            Se não, vai para
            <select value={etapa.senao ?? ""} onChange={(e) => aoMudar({ senao: e.target.value || null })}>
              <option value="">—</option>
              {destinos.map((d) => <option key={d.id} value={d.id}>{d.titulo}</option>)}
            </select>
          </label>
        </fieldset>
      )}

      {etapa.tipo === "inicio" && (
        <p className="legenda">O início é o formulário preenchido por quem pede. Edite-o na aba Formulário.</p>
      )}
      {etapa.tipo !== "inicio" && (
        <button type="button" className="botao botao-secundario botao-pequeno" onClick={aoRemover}>
          Remover etapa
        </button>
      )}
    </div>
  );
}
