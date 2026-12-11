import { AnimatePresence, motion } from "motion/react";
import { cn } from "@/lib/utils";

/** Símbolo do BPM Lite: uma folha (leve, natureza) num degradê de verde a azul elétrico, com uma
    faísca (energia); a nervura da folha é o fluxo do processo: início, etapa e decisão ligados. */
export function SimboloBpmLite({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" aria-hidden="true" className={cn("size-8 shrink-0", className)}>
      <defs>
        <linearGradient id="bpm-lite-fundo" x1="2" y1="30" x2="30" y2="2" gradientUnits="userSpaceOnUse">
          <stop stopColor="#047857" />
          <stop offset=".35" stopColor="#10b981" />
          <stop offset=".72" stopColor="#0ea5e9" />
          <stop offset="1" stopColor="#2563eb" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#bpm-lite-fundo)" />
      <path d="M6.5 25.5C6.5 14.7 14.7 6.5 25.5 6.5c0 10.8-8.2 19-19 19Z" fill="#fff" fillOpacity=".2"
        stroke="#fff" strokeWidth="1.5" strokeLinejoin="round" />
      <path d="M4.9 27.1 6.5 25.5M12.9 19.1 14.6 17.4M17.4 14.6 19.1 12.9" stroke="#fff" strokeWidth="1.5"
        strokeLinecap="round" />
      <circle cx="11.6" cy="20.4" r="1.7" fill="#059669" stroke="#fff" strokeWidth="1.4" />
      <circle cx="16" cy="16" r="2" fill="#fff" />
      <rect x="19" y="9.4" width="3.2" height="3.2" rx=".8" fill="#fff" transform="rotate(45 20.6 11)" />
      {/* faísca: energia */}
      <path d="M8.6 5.2 9.3 7.7 11.8 8.4 9.3 9.1 8.6 11.6 7.9 9.1 5.4 8.4 7.9 7.7Z" fill="#fff" fillOpacity=".9" />
    </svg>
  );
}

/** Logo do BPM Lite (símbolo + nome); recolhido, só o símbolo. Entra com animação e reage ao mouse. */
export function Marca({ compacta = false, pequena = false, className }: {
  compacta?: boolean;
  pequena?: boolean;
  className?: string;
}) {
  return (
    <motion.span
      initial={{ opacity: 0, y: 6, filter: "blur(4px)" }}
      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      whileHover={{ scale: 1.04 }}
      whileTap={{ scale: 0.96 }}
      transition={{ type: "spring", stiffness: 260, damping: 20 }}
      className={cn("inline-flex select-none items-center gap-2.5", className)}
    >
      <SimboloBpmLite className={pequena ? "size-6" : undefined} />
      <AnimatePresence initial={false}>
        {!compacta && (
          <motion.span
            initial={{ opacity: 0, x: -6 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -6 }}
            className={cn("whitespace-nowrap leading-none tracking-tight", pequena ? "text-[15px]" : "text-[19px]")}
          >
            <span className="font-bold text-foreground">BPM</span>{" "}
            <span className="bg-gradient-to-r from-emerald-600 to-blue-600 bg-clip-text font-medium text-transparent">Lite</span>
          </motion.span>
        )}
      </AnimatePresence>
    </motion.span>
  );
}

export type MarcaEmpresa = "shoulder" | "haight" | "oriba";

const LOGOS: Record<MarcaEmpresa, { nome: string; logo: string; simbolo?: string; altura: string }> = {
  shoulder: { nome: "Shoulder", logo: "/marca/logo-shoulder.png", simbolo: "/marca/simbolo-shoulder.png", altura: "h-6" },
  haight: { nome: "Haight", logo: "/marca/logo-haight.png", altura: "h-7" },
  oriba: { nome: "Oriba", logo: "/marca/logo-oriba.png", altura: "h-6" },
};

/** A marca pelo domínio do e-mail que vem do Okta (@shoulder…, @haight…, @oriba…).
    Sem e-mail ou domínio de outra empresa (ex.: o login de desenvolvimento): Shoulder. */
export function marcaDoEmail(email: string | null | undefined): MarcaEmpresa {
  const dominio = (email ?? "").split("@")[1]?.toLowerCase() ?? "";
  const primeiro = dominio.split(".")[0];
  if (primeiro === "haight") return "haight";
  if (primeiro === "oriba") return "oriba";
  return "shoulder";
}

function LogoEmpresa({ marca, className }: { marca: MarcaEmpresa; className?: string }) {
  const m = LOGOS[marca];
  return (
    <motion.img
      key={marca}
      src={m.logo}
      alt={m.nome}
      draggable={false}
      initial={{ opacity: 0, y: 6, filter: "blur(4px)" }}
      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      whileHover={{ scale: 1.05 }}
      transition={{ type: "spring", stiffness: 260, damping: 20 }}
      className={cn(m.altura, "w-auto select-none", className)}
    />
  );
}

/** Logo da marca de quem entrou (pelo e-mail) com o quadradinho do BPM Lite ao lado, sem o
    nome (o nome "BPM Lite" fica só no login, pedido do Juliano). Recolhido, um em cima do outro. */
export function MarcaDaEmpresa({ marca, compacta = false, deitada = false, className }: {
  marca: MarcaEmpresa;
  compacta?: boolean;
  deitada?: boolean;
  className?: string;
}) {
  const m = LOGOS[marca];
  if (compacta)
    return (
      <span className={cn("flex flex-col items-center gap-2", className)}>
        {m.simbolo ? (
          <img src={m.simbolo} alt={m.nome} className="h-7 w-auto select-none" draggable={false} />
        ) : (
          <img src={m.logo} alt={m.nome} className="h-auto w-12 select-none" draggable={false} />
        )}
        <SimboloBpmLite className="size-7" />
      </span>
    );
  return (
    <span className={cn("flex items-center gap-3", className)}>
      <LogoEmpresa marca={marca} className={deitada ? "h-5" : undefined} />
      <span className="h-6 w-px bg-border" aria-hidden="true" />
      <SimboloBpmLite className={deitada ? "size-6" : "size-7"} />
    </span>
  );
}
