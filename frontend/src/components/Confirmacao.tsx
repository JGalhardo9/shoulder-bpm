/* Confirmação de uma ação que não dá para desfazer pela tela (remover, apagar). */
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/sobreposicoes";

export function Confirmacao({ aberto, titulo, texto, botao, ocupado = false, aoConfirmar, aoFechar }: {
  aberto: boolean;
  titulo: string;
  texto: string;
  botao: string;
  ocupado?: boolean;
  aoConfirmar: () => void;
  aoFechar: () => void;
}) {
  return (
    <Dialog open={aberto} onOpenChange={(v) => !v && aoFechar()}>
      <DialogContent titulo={titulo} className="max-w-md">
        <p className="text-sm text-muted-foreground">{texto}</p>
        <div className="flex justify-end gap-2 pt-4">
          <Button variant="ghost" onClick={aoFechar}>Cancelar</Button>
          <Button variant="destructive" disabled={ocupado} onClick={aoConfirmar}>{botao}</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
