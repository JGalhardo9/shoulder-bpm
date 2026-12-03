import { useEffect, useMemo, useRef, useState } from "react";
import { Trash2 } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, type ProblemaVerificacao, type ProcedureCatalogo, type Funcao, type Processo, type UsuarioAdmin } from "../api";
import EditorFormulario from "../construtor/EditorFormulario";
import ExportarDados from "../construtor/ExportarDados";
import ModeladorBpmn from "../construtor/ModeladorBpmn";
import Versoes from "../construtor/Versoes";
import { Confirmacao } from "@/components/Confirmacao";
import { toast } from "@/components/ui/avisos";

type Aba = "comecar" | "etapas" | "formulario" | "exportar" | "publicar" | "versoes";
const ABAS: { id: Aba; titulo: string }[] = [
  { id: "comecar", titulo: "1. Começar" },
  { id: "etapas", titulo: "2. Fluxo" },
  { id: "formulario", titulo: "3. Formulário" },
  { id: "exportar", titulo: "4. Exportar dados" },
  { id: "publicar", titulo: "5. Publicar" },
  { id: "versoes", titulo: "Versões" },
];

export default function ConstrutorEditor() {
  const { codigo = "" } = useParams();
  const [processo, setProcesso] = useState<Processo | null>(null);
  const [problemas, setProblemas] = useState<ProblemaVerificacao[]>([]);
  const [versaoPublicada, setVersaoPublicada] = useState<number | null>(null);
  const [catalogo, setCatalogo] = useState<ProcedureCatalogo[]>([]);
  const [usuarios, setUsuarios] = useState<UsuarioAdmin[]>([]);
  const [funcoes, setFuncoes] = useState<Funcao[]>([]);
  const [recarga, setRecarga] = useState(0); // muda quando o rascunho é trocado por inteiro
  const [apagando, setApagando] = useState(false);
  const navegar = useNavigate();
  const [aba, setAba] = useState<Aba>("etapas");
  const [salvo, setSalvo] = useState<"salvo" | "salvando" | "erro">("salvo");
  const [aviso, setAviso] = useState<{ tipo: "ok" | "erro"; texto: string } | null>(null);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    Promise.all([api.rascunho(codigo), api.catalogo()])
      .then(([r, cat]) => {
        setProcesso(r.processo);
        setProblemas(r.problemas);
        setVersaoPublicada(r.versao_publicada);
        setCatalogo(cat);
      })
      .catch((e: Error) => setAviso({ tipo: "erro", texto: e.message }));
  }, [codigo]);
  useEffect(() => {
    api.usuarios().then(setUsuarios).catch(() => undefined);
    api.funcoes().then(setFuncoes).catch(() => undefined);
  }, []);
  const recarregarFuncoes = () => {
    api.funcoes().then(setFuncoes).catch(() => undefined);
  };

  // salvamento automático do rascunho (espera a pessoa parar de mexer)
  const mudar = (p: Processo) => {
    setProcesso(p);
    setSalvo("salvando");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => {
      try {
        const r = await api.salvarRascunho(p);
        setProblemas(r.problemas);
        setSalvo("salvo");
      } catch (e) {
        setSalvo("erro");
        setAviso({ tipo: "erro", texto: (e as Error).message });
      }
    }, 700);
  };
  useEffect(() => () => window.clearTimeout(timer.current), []);

  const idsComProblema = useMemo(() => new Set(problemas.map((p) => p.item).filter(Boolean) as string[]), [problemas]);

  if (!processo) return aviso ? <p className="aviso-erro">{aviso.texto}</p> : null;

  const publicar = async () => {
    setAviso(null);
    try {
      window.clearTimeout(timer.current);
      await api.salvarRascunho(processo);
      const r = await api.publicar(processo.codigo);
      setVersaoPublicada(r.versao_publicada);
      const novo = await api.rascunho(processo.codigo);
      setProcesso(novo.processo);
      setProblemas(novo.problemas);
      setAviso({ tipo: "ok", texto: `Versão ${r.versao_publicada} publicada. Pedidos novos já usam esta versão; os abertos terminam na anterior.` });
    } catch (e) {
      setAviso({ tipo: "erro", texto: (e as Error).message });
    }
  };

  const descartar = async () => {
    if (!window.confirm("Descartar todas as alterações não publicadas?")) return;
    try {
      await api.descartarRascunho(processo.codigo);
      const r = await api.rascunho(processo.codigo);
      setProcesso(r.processo);
      setProblemas(r.problemas);
      setAviso({ tipo: "ok", texto: "Alterações descartadas. O rascunho voltou a ser igual à versão no ar." });
    } catch (e) {
      setAviso({ tipo: "erro", texto: (e as Error).message });
    }
  };

  const recarregarRascunho = async () => {
    const r = await api.rascunho(processo.codigo);
    setProcesso(r.processo);
    setProblemas(r.problemas);
    setRecarga((n) => n + 1);
    setAba("etapas");
  };

  const apagar = async () => {
    try {
      await api.apagarProcesso(processo.codigo);
      toast.success(`Processo ${processo.codigo} apagado.`);
      navegar("/admin/construtor");
    } catch (e) {
      toast.error((e as Error).message);
      setApagando(false);
    }
  };

  // formulário ainda vazio (processo recém-criado): não acusa nada na aba; o Publicar continua avisando
  const formularioVazio = processo.formulario.passos.every((p) => p.secoes.every((s) => s.campos.length === 0));
  const porAba = (onde: string) =>
    onde === "formulario" && formularioVazio ? 0 : problemas.filter((p) => p.onde === onde).length;

  return (
    <div className="construtor">
      <section className="cartao cabecalho-construtor">
        <Link to="/admin/construtor" className="voltar">← Construtor</Link>
        <div className="cabecalho-cartao">
          <div>
            <span className="codigo-processo">{processo.codigo} · {processo.area}</span>
            <h1>{processo.nome}</h1>
          </div>
          <div className="estado-rascunho">
            <span className="legenda">
              Rascunho da v{processo.versao}
              {versaoPublicada ? ` · no ar: v${versaoPublicada}` : " · ainda não publicado"}
            </span>
            <span className={`legenda salvo-${salvo}`} role="status">
              {salvo === "salvando" ? "Salvando…" : salvo === "erro" ? "Erro ao salvar" : "Rascunho salvo"}
            </span>
            <button type="button" onClick={() => setApagando(true)}
              className="mt-2 inline-flex items-center gap-2 self-end rounded-lg border border-destructive/30 bg-destructive/5 px-3.5 py-2 text-sm font-medium text-destructive transition-all hover:border-destructive/60 hover:bg-destructive/10 hover:shadow-sm">
              <Trash2 className="size-4" /> Apagar processo
            </button>
          </div>
        </div>
        <div className="abas" role="tablist">
          {ABAS.map((a) => {
            const n = a.id === "etapas" ? porAba("etapas") : a.id === "formulario" ? porAba("formulario") : a.id === "exportar" ? porAba("exportacao") : 0;
            return (
              <button key={a.id} type="button" role="tab" aria-selected={aba === a.id}
                className={aba === a.id ? "ativa" : ""} onClick={() => setAba(a.id)}>
                {a.titulo}
                {n > 0 && <span className="selo" aria-label={`${n} pendência(s)`}>{n}</span>}
              </button>
            );
          })}
        </div>
      </section>

      {aviso && <p role="status" className={aviso.tipo === "erro" ? "aviso aviso-erro-caixa" : "aviso aviso-ok"}>{aviso.texto}</p>}

      {aba === "comecar" && (
        <section className="cartao">
          <h2>Começar</h2>
          <div className="grade-form">
            <label className="campo">
              Código
              <input value={processo.codigo} readOnly />
            </label>
            <label className="campo">
              Nome
              <input value={processo.nome} onChange={(e) => mudar({ ...processo, nome: e.target.value })} />
            </label>
            <label className="campo">
              Área
              <input value={processo.area} onChange={(e) => mudar({ ...processo, area: e.target.value })} />
            </label>
            <label className="campo largura-3" style={{ gridColumn: "1 / -1" }}>
              Descrição <span className="legenda">(aparece no cartão do processo)</span>
              <input value={processo.descricao} onChange={(e) => mudar({ ...processo, descricao: e.target.value })} />
            </label>
          </div>
        </section>
      )}

      {aba === "etapas" && (
        <ModeladorBpmn key={recarga} processo={processo} catalogo={catalogo} usuarios={usuarios} funcoes={funcoes} aoMudarFuncoes={recarregarFuncoes} idsComProblema={idsComProblema} aoMudar={mudar} />
      )}

      {aba === "versoes" && (
        <Versoes codigo={processo.codigo} temAlteracoes aoRestaurar={() => void recarregarRascunho()} />
      )}

      <Confirmacao
        aberto={apagando}
        titulo={`Apagar o processo ${processo.codigo}?`}
        texto="Ele some do Workspace e do Construtor, e ninguém consegue abrir pedidos novos. Os pedidos já feitos continuam no histórico de quem participou. Só dá para apagar quando não há pedidos em andamento."
        botao="Apagar processo"
        aoConfirmar={() => void apagar()}
        aoFechar={() => setApagando(false)}
      />

      {aba === "formulario" && (
        <EditorFormulario processo={processo} catalogo={catalogo} idsComProblema={idsComProblema} aoMudar={mudar} />
      )}

      {aba === "exportar" && (
        <ExportarDados processo={processo} problemas={problemas} aoMudar={mudar} />
      )}

      {aba === "publicar" && (
        <section className="cartao">
          <h2>Verificação</h2>
          {problemas.length === 0 ? (
            <p className="aviso aviso-ok">Tudo certo: toda etapa humana tem responsável e prazo, as procedures estão ligadas e não há etapas sem saída.</p>
          ) : (
            <>
              <p className="legenda" style={{ margin: 0 }}>Corrija estes pontos para poder publicar:</p>
              <ul className="lista-problemas">
                {problemas.map((p, i) => (
                  <li key={i}>
                    <button type="button" className="botao-link" onClick={() => setAba(p.onde === "formulario" ? "formulario" : p.onde === "exportacao" ? "exportar" : "etapas")}>
                      {p.onde === "formulario" ? "Formulário" : p.onde === "exportacao" ? "Exportar dados" : "Fluxo"}
                    </button>{" "}
                    {p.mensagem}
                  </li>
                ))}
              </ul>
            </>
          )}
          <div className="acoes">
            <button type="button" className="botao botao-avocado" disabled={problemas.length > 0 || salvo === "salvando"} onClick={publicar}>
              Publicar versão {processo.versao}
            </button>
            {versaoPublicada && (
              <button type="button" className="botao botao-secundario" onClick={descartar}>Descartar alterações</button>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
