import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, CircleCheck, ListChecks, LoaderCircle, Trash2, TriangleAlert } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ErroComLocal, type ProblemaVerificacao, type ProcedureCatalogo, type Funcao, type Processo, type UsuarioAdmin } from "../api";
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
/** Onde o backend diz que está o problema -> aba da tela. */
const ABA_DE: Record<string, Aba> = { comecar: "comecar", etapas: "etapas", formulario: "formulario", exportacao: "exportar" };
const NOME_ABA: Record<string, string> = { comecar: "Começar", etapas: "Fluxo", formulario: "Formulário", exportacao: "Exportar dados" };
/** Pedido para a aba mostrar e destacar um item (campo, etapa ou função). `n` muda a cada pedido. */
export type Foco = { item: string | null; n: number };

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
  const [aviso, setAviso] = useState<{ tipo: "ok" | "erro"; texto: string; onde?: string | null; item?: string | null } | null>(null);
  const [foco, setFoco] = useState<Foco>({ item: null, n: 0 });
  /** Resultado do botão "Conferir fluxo" (null = ainda não conferido desde a última mudança). */
  const [conferencia, setConferencia] = useState<ProblemaVerificacao[] | "conferindo" | null>(null);
  /** Leva a pessoa até onde está o problema: abre a aba e destaca o item. */
  const irPara = (onde: string | null | undefined, item: string | null | undefined) => {
    const destino = onde ? ABA_DE[onde] : undefined;
    if (!destino) return;
    setAba(destino);
    setFoco((f) => ({ item: item ?? null, n: f.n + 1 }));
  };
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
    setConferencia(null);
    setSalvo("salvando");
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(async () => {
      try {
        const r = await api.salvarRascunho(p);
        setProblemas(r.problemas);
        setSalvo("salvo");
        setAviso((a) => (a?.tipo === "erro" ? null : a)); // salvou: o erro anterior foi corrigido
      } catch (e) {
        setSalvo("erro");
        const local = e instanceof ErroComLocal ? e : null;
        setAviso({ tipo: "erro", texto: (e as Error).message, onde: local?.onde, item: local?.item });
        if (local) irPara(local.onde, local.item); // leva direto para onde está o erro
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

  /** Salva na hora e confere só o desenho: funções, setas, decisões e procedures das automações. */
  const conferirFluxo = async () => {
    setConferencia("conferindo");
    window.clearTimeout(timer.current);
    try {
      const r = await api.salvarRascunho(processo);
      setProblemas(r.problemas);
      setSalvo("salvo");
      setConferencia(r.problemas.filter((p) => p.onde === "etapas"));
    } catch (e) {
      setConferencia(null);
      setSalvo("erro");
      const local = e instanceof ErroComLocal ? e : null;
      setAviso({ tipo: "erro", texto: (e as Error).message, onde: local?.onde, item: local?.item });
      if (local) irPara(local.onde, local.item);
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
        <Link to="/admin/construtor" className="voltar"><ArrowLeft aria-hidden="true" /> Construtor</Link>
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

      {aviso && (aviso.tipo === "erro" ? (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-sm text-destructive">
          <TriangleAlert className="size-5 shrink-0" />
          <span className="min-w-0 flex-1">
            <strong className="block font-semibold">Não foi possível salvar</strong>
            {aviso.texto}
          </span>
          {aviso.onde && ABA_DE[aviso.onde] && (
            <button type="button" onClick={() => irPara(aviso.onde, aviso.item)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-destructive/40 bg-white px-3 py-1.5 font-medium transition-colors hover:bg-destructive/10">
              Ir para {NOME_ABA[aviso.onde]} <ArrowRight className="size-4" />
            </button>
          )}
          <button type="button" onClick={() => setAviso(null)} className="text-xs underline-offset-2 hover:underline">Fechar</button>
        </div>
      ) : <p role="status" className="aviso aviso-ok">{aviso.texto}</p>)}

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
              <input id="processo-nome" autoFocus={aviso?.onde === "comecar"} value={processo.nome} onChange={(e) => mudar({ ...processo, nome: e.target.value })} />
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
        <section className="cartao flex flex-col gap-3" aria-label="Conferir o fluxo">
          <div className="flex flex-wrap items-center gap-3">
            <span className="min-w-0 flex-1 text-sm text-muted-foreground">
              Terminou de desenhar? Confira se toda atividade tem uma função, se as decisões têm as duas saídas e se nada ficou solto.
            </span>
            <button type="button" onClick={() => void conferirFluxo()} disabled={conferencia === "conferindo"}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground shadow-sm transition-all hover:bg-primary/90 hover:shadow disabled:opacity-60">
              {conferencia === "conferindo" ? <LoaderCircle className="size-4 animate-spin" /> : <ListChecks className="size-4" />}
              Conferir fluxo
            </button>
          </div>
          {Array.isArray(conferencia) && (conferencia.length === 0 ? (
            <p role="status" className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-sm text-emerald-800">
              <CircleCheck className="size-4 shrink-0" /> Tudo certo com o fluxo: toda atividade tem responsável, as decisões têm saída e nenhuma etapa ficou sem caminho.
            </p>
          ) : (
            <div role="alert" className="flex flex-col gap-2">
              <p className="m-0 text-sm font-medium text-amber-800">
                {conferencia.length === 1 ? "Há 1 ponto para corrigir no fluxo" : `Há ${conferencia.length} pontos para corrigir no fluxo`}. Clique para ir até ele.
              </p>
              <ul className="flex flex-col gap-2">
                {conferencia.map((p, i) => (
                  <li key={i}>
                    <button type="button" onClick={() => irPara(p.onde, p.item)}
                      className="flex w-full items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-left text-sm transition-all hover:border-amber-400 hover:shadow-sm">
                      <TriangleAlert className="size-4 shrink-0 text-amber-600" />
                      <span className="min-w-0 flex-1 text-zinc-800">{p.mensagem}</span>
                      <ArrowRight className="size-4 shrink-0 text-amber-700" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      )}

      {aba === "etapas" && (
        <ModeladorBpmn key={recarga} processo={processo} catalogo={catalogo} usuarios={usuarios} funcoes={funcoes} aoMudarFuncoes={recarregarFuncoes} idsComProblema={idsComProblema} foco={foco} aoMudar={mudar} />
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
        <EditorFormulario processo={processo} catalogo={catalogo} idsComProblema={idsComProblema} foco={foco} aoMudar={mudar} />
      )}

      {aba === "exportar" && (
        <ExportarDados processo={processo} problemas={problemas} foco={foco} aoMudar={mudar} />
      )}

      {aba === "publicar" && (
        <section className="cartao">
          <h2>Verificação</h2>
          {problemas.length === 0 ? (
            <p className="aviso aviso-ok">Tudo certo: toda atividade tem uma função responsável, as procedures estão ligadas e não há etapas sem saída.</p>
          ) : (
            <>
              <p className="legenda" style={{ margin: 0 }}>
                Corrija {problemas.length === 1 ? "este ponto" : `estes ${problemas.length} pontos`} para poder publicar. Clique {problemas.length === 1 ? "nele" : "num deles"} para ir até lá.
              </p>
              <ul className="flex flex-col gap-2">
                {problemas.map((p, i) => (
                  <li key={i}>
                    <button type="button" onClick={() => irPara(p.onde, p.item)}
                      className="group flex w-full items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-left text-sm transition-all hover:border-amber-400 hover:shadow-sm">
                      <TriangleAlert className="size-4 shrink-0 text-amber-600" />
                      <span className="shrink-0 rounded-md bg-white px-2 py-0.5 text-xs font-semibold text-amber-800 ring-1 ring-amber-200">
                        {NOME_ABA[p.onde] ?? "Geral"}
                      </span>
                      <span className="min-w-0 flex-1 text-zinc-800">{p.mensagem}</span>
                      <ArrowRight className="size-4 shrink-0 text-amber-700 opacity-0 transition-opacity group-hover:opacity-100" />
                    </button>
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
