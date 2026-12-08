/* Importar um processo exportado de outro ambiente (ex.: de homologação para produção).
   O arquivo vira o rascunho daqui: só entra no ar quando alguém publicar. */
import { CircleAlert, CircleCheck, FileUp, LoaderCircle, TriangleAlert, Upload } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api, type PreviaImportacao } from "@/api";
import { toast } from "@/components/ui/avisos";
import { Button } from "@/components/ui/button";
import { Confirmacao } from "@/components/Confirmacao";
import { Dialog, DialogContent } from "@/components/ui/sobreposicoes";
import { quando } from "@/pages/formatos";
import { SeloSigla } from "@/pages/visual";

const NOME_AMBIENTE: Record<string, string> = { dev: "desenvolvimento", hml: "homologação", prod: "produção" };

function Bloco({ tipo, titulo, children }: { tipo: "ok" | "atencao"; titulo: string; children?: ReactNode }) {
  const Icone = tipo === "ok" ? CircleCheck : TriangleAlert;
  return (
    <div className={tipo === "ok"
      ? "flex gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50/60 px-3 py-2.5 text-sm text-emerald-900"
      : "flex gap-2.5 rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2.5 text-sm text-amber-950"}>
      <Icone className={tipo === "ok" ? "mt-0.5 size-4 shrink-0 text-emerald-600" : "mt-0.5 size-4 shrink-0 text-amber-600"} />
      <div className="flex min-w-0 flex-col gap-1">
        <span className="font-medium">{titulo}</span>
        {children && <div className="text-[13px] opacity-90">{children}</div>}
      </div>
    </div>
  );
}

function Lista({ itens }: { itens: string[] }) {
  return (
    <ul className="flex flex-wrap gap-1.5">
      {itens.map((i) => <li key={i} className="rounded-md bg-card px-1.5 py-0.5 font-mono text-xs text-foreground ring-1 ring-amber-200">{i}</li>)}
    </ul>
  );
}

export function ImportarProcesso() {
  const entrada = useRef<HTMLInputElement>(null);
  const [pacote, setPacote] = useState<unknown>(null);
  const [previa, setPrevia] = useState<PreviaImportacao | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [confirmar, setConfirmar] = useState(false);
  const navigate = useNavigate();

  const fechar = () => { setPacote(null); setPrevia(null); setErro(null); setConfirmar(false); };

  const escolher = async (arquivo: File | undefined) => {
    if (!arquivo) return;
    setErro(null);
    setPrevia(null);
    setOcupado(true);
    try {
      let dados: unknown;
      try {
        dados = JSON.parse(await arquivo.text());
      } catch {
        throw new Error("Este arquivo não é um processo exportado do BPM2.");
      }
      setPacote(dados);
      setPrevia(await api.previaImportacao(dados));
    } catch (e) {
      setPacote({});
      setErro((e as Error).message);
    } finally {
      setOcupado(false);
      if (entrada.current) entrada.current.value = "";
    }
  };

  const importar = async () => {
    if (!previa) return;
    setConfirmar(false);
    setOcupado(true);
    try {
      const r = await api.importarProcesso(pacote);
      toast.success(`${r.processo.codigo} importado como rascunho. Confira e publique para colocar no ar.`);
      navigate(`/admin/construtor/${encodeURIComponent(r.processo.codigo)}`);
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setOcupado(false);
    }
  };

  const avisos = previa ? previa.funcoes_faltando.length + previa.objetos_faltando.length : 0;

  return (
    <>
      <input ref={entrada} type="file" accept=".json,application/json" className="hidden"
        aria-label="Arquivo do processo" onChange={(e) => void escolher(e.target.files?.[0])} />
      <Button variant="outline" disabled={ocupado && pacote === null} onClick={() => entrada.current?.click()}>
        {ocupado && pacote === null ? <LoaderCircle className="animate-spin" /> : <Upload />} Importar processo
      </Button>

      <Dialog open={pacote !== null} onOpenChange={(v) => !v && fechar()}>
        <DialogContent className="max-w-xl" titulo="Importar processo"
          descricao="O arquivo vira o rascunho deste ambiente. Nada vai para o ar até você publicar.">
          {erro && (
            <p role="alert" className="flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2.5 text-sm text-destructive">
              <CircleAlert className="mt-0.5 size-4 shrink-0" /> {erro}
            </p>
          )}
          {previa && (
            <div className="flex flex-col gap-3">
              <div className="flex items-center gap-3 rounded-lg border border-border bg-muted/40 px-3 py-3">
                <FileUp className="size-5 shrink-0 text-muted-foreground" />
                <div className="flex min-w-0 flex-col">
                  <span className="flex items-center gap-2 text-sm font-medium">
                    <SeloSigla>{previa.codigo}</SeloSigla> <span className="truncate">{previa.nome}</span>
                  </span>
                  <span className="text-xs text-muted-foreground">
                    Versão {previa.versao_origem} de {NOME_AMBIENTE[previa.ambiente_origem] ?? previa.ambiente_origem} ·
                    exportada por {previa.exportado_por} em {quando(previa.exportado_em)}
                  </span>
                </div>
              </div>

              <p className="text-sm">
                {previa.novo
                  ? <>Processo <strong>novo</strong> aqui: vira um rascunho da versão 1.</>
                  : <>Já existe aqui{previa.versao_no_ar ? <> (no ar: v{previa.versao_no_ar})</> : null}: o arquivo vira o
                    rascunho da <strong>versão {previa.versao_rascunho}</strong>. Os pedidos em andamento não mudam.</>}
              </p>
              {previa.substitui_rascunho && (
                <Bloco tipo="atencao" titulo="Já há alterações não publicadas aqui">
                  Elas serão trocadas pelo conteúdo do arquivo.
                </Bloco>
              )}

              {previa.funcoes_faltando.length > 0 && (
                <Bloco tipo="atencao" titulo="Funções que não existem neste ambiente">
                  <p className="mb-1.5">Crie em Usuários › Funções, com o mesmo nome, antes de publicar.</p>
                  <Lista itens={previa.funcoes_faltando} />
                </Bloco>
              )}
              {previa.objetos_faltando.length > 0 && (
                <Bloco tipo="atencao" titulo="Objetos de banco fora das Fontes de dados daqui">
                  <p className="mb-1.5">Peça para o DBA criar (se faltar) e para a TI liberar antes de publicar.</p>
                  <Lista itens={previa.objetos_faltando} />
                </Bloco>
              )}
              {previa.tabelas_exportacao.length > 0 && (
                <Bloco tipo="atencao" titulo="Tabelas do Exportar dados">
                  <p className="mb-1.5">Confira se existem neste banco:</p>
                  <Lista itens={previa.tabelas_exportacao} />
                </Bloco>
              )}
              {avisos === 0 && previa.problemas.length === 0 && (
                <Bloco tipo="ok" titulo="Tudo confere: funções e objetos de banco existem aqui." />
              )}
              {previa.problemas.length > 0 && (
                <p className="text-xs text-muted-foreground">
                  A verificação ao publicar aponta {previa.problemas.length} ponto{previa.problemas.length === 1 ? "" : "s"} a
                  corrigir; você os vê no construtor depois de importar.
                </p>
              )}
            </div>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="ghost" onClick={fechar}>Cancelar</Button>
            <Button disabled={!previa || ocupado} onClick={() => setConfirmar(true)}>
              {ocupado ? <LoaderCircle className="animate-spin" /> : <Upload />} Importar como rascunho
            </Button>
          </div>
        </DialogContent>
      </Dialog>
      {previa && (
        <Confirmacao aberto={confirmar} perigo={false} icone={<Upload />}
          titulo={`Importar ${previa.codigo}?`}
          texto={previa.novo
            ? `${previa.codigo} · ${previa.nome} entra neste ambiente como rascunho da versão 1. Nada vai para o ar até você publicar.`
            : `O arquivo vira o rascunho da versão ${previa.versao_rascunho} de ${previa.codigo}${previa.substitui_rascunho ? ", no lugar das alterações não publicadas" : ""}. A versão no ar só muda quando você publicar.`}
          botao="Importar" ocupado={ocupado} aoConfirmar={() => void importar()} aoFechar={() => setConfirmar(false)} />
      )}
    </>
  );
}
