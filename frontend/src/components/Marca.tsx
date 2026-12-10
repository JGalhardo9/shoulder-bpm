import { Workflow } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { cn } from "@/lib/utils";

/** Marca neutra do sistema (vale para todas as marcas do grupo). */
export function Marca({ compacta = false, className }: { compacta?: boolean; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm shadow-primary/30">
        <Workflow className="size-[18px]" strokeWidth={2.25} />
      </span>
      {!compacta && <span className="text-[17px] font-semibold tracking-tight text-foreground">BPM lite</span>}
    </span>
  );
}

/** Logo da Shoulder no menu lateral (pedido do Juliano); recolhido, só o símbolo.
    Entra com um leve deslize, troca entre logo e símbolo com animação e reage ao mouse. */
export function MarcaShoulder({ compacta = false, className }: { compacta?: boolean; className?: string }) {
  return (
    <AnimatePresence mode="wait" initial={true}>
      <motion.img
        key={compacta ? "simbolo" : "logo"}
        src={compacta ? "/marca/simbolo-shoulder.png" : "/marca/logo-shoulder.png"}
        alt="Shoulder"
        initial={{ opacity: 0, y: 6, scale: 0.92, filter: "blur(4px)" }}
        animate={{ opacity: 1, y: 0, scale: 1, filter: "blur(0px)" }}
        exit={{ opacity: 0, scale: 0.9, filter: "blur(3px)" }}
        whileHover={compacta ? { rotate: 180, scale: 1.08 } : { scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        transition={{ type: "spring", stiffness: 260, damping: 20 }}
        className={cn(compacta ? "h-8 w-auto" : "h-6 w-auto", "select-none", className)}
        draggable={false}
      />
    </AnimatePresence>
  );
}
