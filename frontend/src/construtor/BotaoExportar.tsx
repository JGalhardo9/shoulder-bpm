/* Exportar uma versão publicada, com confirmação antes de baixar o arquivo. */
import { Download } from "lucide-react";
import { useState, type ComponentProps } from "react";
import { api } from "@/api";
import { toast } from "@/components/ui/avisos";
import { Button } from "@/components/ui/button";
import { Confirmacao } from "@/components/Confirmacao";

export function BotaoExportar({ codigo, versao, rotulo = "Exportar", ...props }: {
  codigo: string;
  versao: number;
  rotulo?: string;
} & Omit<ComponentProps<typeof Button>, "onClick" | "children">) {
  const [confirmar, setConfirmar] = useState(false);
  const baixar = () => {
    const a = document.createElement("a");
    a.href = api.urlExportar(codigo, versao);
    a.download = "";
    document.body.appendChild(a);
    a.click();
    a.remove();
    setConfirmar(false);
    toast.success(`Arquivo da versão ${versao} de ${codigo} baixado. Importe-o no outro ambiente.`);
  };
  return (
    <>
      <Button variant="outline" {...props} onClick={() => setConfirmar(true)}
        title="Baixa a versão num arquivo, para importar em outro ambiente (ex.: de homologação para produção)">
        <Download /> {rotulo}
      </Button>
      <Confirmacao aberto={confirmar} perigo={false} icone={<Download />}
        titulo={`Exportar a versão ${versao} de ${codigo}?`}
        texto="Vai ser baixado um arquivo com o processo inteiro (fluxo, formulário e exportação de dados), para importar em outro ambiente. Nada muda neste ambiente."
        botao="Exportar" aoConfirmar={baixar} aoFechar={() => setConfirmar(false)} />
    </>
  );
}
