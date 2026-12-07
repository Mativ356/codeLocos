// Piezas del diseño de Figma (spec 006, D4): mismas clases de Tailwind que `Pronóstico Justo/`.
import type { ReactNode } from "react";
import type { Etiqueta as TipoEtiqueta } from "./api";
import { numero } from "./formato";

export type IconName =
  | "home"
  | "calendar"
  | "chart"
  | "database"
  | "users"
  | "settings"
  | "search"
  | "chevron"
  | "sparkles"
  | "clock"
  | "check"
  | "warning"
  | "download"
  | "more"
  | "help"
  | "bell"
  | "lock"
  | "arrow"
  | "close";

export function Icon({ name, size = 18, className = "" }: { name: IconName; size?: number; className?: string }) {
  const paths: Record<IconName, ReactNode> = {
    home: <><path d="m3 10 9-7 9 7"/><path d="M5 9v11h14V9M9 20v-6h6v6"/></>,
    calendar: <><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/></>,
    chart: <><path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/></>,
    database: <><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12v7c0 1.7 3.6 3 8 3s8-1.3 8-3v-7"/></>,
    users: <><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/></>,
    settings: <><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4V21a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 3 14H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.6v-.2h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1Z"/></>,
    search: <><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></>,
    chevron: <path d="m9 18 6-6-6-6"/>,
    sparkles: <><path d="m12 3 1.2 3.8L17 8l-3.8 1.2L12 13l-1.2-3.8L7 8l3.8-1.2L12 3Z"/><path d="m19 14 .7 2.3L22 17l-2.3.7L19 20l-.7-2.3L16 17l2.3-.7L19 14ZM5 14l.6 1.9 1.9.6-1.9.6L5 19l-.6-1.9-1.9-.6 1.9-.6L5 14Z"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
    check: <path d="m5 12 4 4L19 6"/>,
    warning: <><path d="M10.3 3.8 2.4 18a2 2 0 0 0 1.7 3h15.8a2 2 0 0 0 1.7-3L13.7 3.8a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4M12 17h.01"/></>,
    download: <><path d="M12 3v12m0 0 4-4m-4 4-4-4M4 19h16"/></>,
    more: <><circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/></>,
    help: <><circle cx="12" cy="12" r="9"/><path d="M9.7 9a2.5 2.5 0 1 1 3.7 2.2c-.9.5-1.4 1-1.4 2.1M12 17h.01"/></>,
    bell: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4"/></>,
    lock: <><rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></>,
    arrow: <><path d="M5 12h14M13 6l6 6-6 6"/></>,
    close: <><path d="m6 6 12 12M18 6 6 18"/></>,
  };

  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className={className}>{paths[name]}</svg>;
}

export function Brand() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#173f2a] text-white">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none"><path d="M6 6.5c3.7 0 6 2.1 6 5.5 0-3.4 2.3-5.5 6-5.5 0 5.5-2 8.5-6 9.5-4-1-6-4-6-9.5Z" fill="currentColor"/><path d="M12 11.5V20" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
      </div>
      <span className="text-[23px] font-bold tracking-[-0.04em] text-[#173f2a]">justo</span>
    </div>
  );
}

// --- Lo que la app agrega, con el mismo lenguaje visual -------------------------------------

const COLOR_ETIQUETA: Record<TipoEtiqueta, string> = {
  medido: "bg-[#e5f1e4] text-[#39704a]",
  estimado: "bg-[#eef0f7] text-[#4f5f8f]",
  supuesto: "bg-[#f5eadc] text-[#986039]",
  ilustrativo: "bg-[#f1f2ef] text-[#7a857e]",
};

// Toda cifra publicada lleva su etiqueta (principio VI).
export function Etiqueta({ tipo }: { tipo: TipoEtiqueta | string | null | undefined }) {
  if (!tipo) return null;
  const clase = COLOR_ETIQUETA[tipo as TipoEtiqueta] ?? COLOR_ETIQUETA.ilustrativo;
  return <span className={`rounded-full px-2 py-0.5 text-[9px] font-bold uppercase tracking-wide ${clase}`}>{tipo}</span>;
}

export function Cifra({ valor, etiqueta, decimales = 1, unidad }: { valor: number | null | undefined; etiqueta?: string | null; decimales?: number; unidad?: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span>{numero(valor ?? null, decimales)}{unidad ? <span className="ml-1 text-[10px] font-normal text-[#9ba29e]">{unidad}</span> : null}</span>
      <Etiqueta tipo={etiqueta}/>
    </span>
  );
}

export function Boton({ children, onClick, tipo = "primario", disabled, type = "button", className = "", nombre }: {
  children: ReactNode; onClick?: () => void; tipo?: "primario" | "secundario" | "texto"; disabled?: boolean;
  type?: "button" | "submit"; className?: string; nombre?: string;
}) {
  const estilos = {
    primario: "flex items-center justify-center gap-2 rounded-xl bg-[#173f2a] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#0f3520] disabled:bg-[#799182]",
    secundario: "flex items-center justify-center gap-2 rounded-xl border border-[#dfe3dd] bg-white px-4 py-3 text-sm font-semibold text-[#526057] hover:bg-[#f7f8f5] disabled:opacity-50",
    texto: "px-3 py-3 text-sm font-semibold text-[#5f6c64] disabled:opacity-50",
  }[tipo];
  return <button type={type} name={nombre} onClick={onClick} disabled={disabled} className={`${estilos} ${className}`}>{children}</button>;
}

export function Cargando({ texto = "Cargando…" }: { texto?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-20 text-center">
      <span className="h-10 w-10 animate-spin rounded-full border-2 border-[#dfe9dd] border-t-[#2f6b43]"/>
      <p className="text-sm text-[#748078]">{texto}</p>
    </div>
  );
}

export function ErrorCaja({ error, reintentar }: { error: unknown; reintentar?: () => void }) {
  if (!error) return null;
  const mensaje = error instanceof Error ? error.message : String(error);
  return (
    <div role="alert" className="mt-4 flex items-start gap-3 rounded-2xl border border-[#ead9d5] bg-[#fcf7f5] p-4">
      <Icon name="warning" size={17} className="mt-0.5 shrink-0 text-[#a85145]"/>
      <div className="flex-1">
        <p className="text-sm leading-relaxed text-[#65443f]">{mensaje}</p>
        {reintentar && <button onClick={reintentar} className="mt-2 text-xs font-bold text-[#8c5b3d]">Reintentar</button>}
      </div>
    </div>
  );
}

export function Aviso({ children, tono = "verde", icono = "sparkles" }: { children: ReactNode; tono?: "verde" | "ambar" | "gris"; icono?: IconName }) {
  const clase = {
    verde: "bg-[#eef3eb] text-[#65736a] [&_svg]:text-[#457154]",
    ambar: "bg-[#f7f0e7] text-[#70513b] [&_svg]:text-[#a96a3d]",
    gris: "bg-[#f7f8f5] text-[#6d7871] [&_svg]:text-[#738078]",
  }[tono];
  return <div className={`flex items-start gap-2 rounded-xl px-4 py-3 text-xs leading-relaxed ${clase}`}><Icon name={icono} size={15} className="mt-0.5 shrink-0"/><div>{children}</div></div>;
}

export function Campo({ etiqueta, error, children }: { etiqueta: string; error?: string[] | string; children: ReactNode }) {
  const mensaje = Array.isArray(error) ? error[0] : error;
  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-semibold text-[#46544c]">{etiqueta}</span>
      {children}
      {mensaje && <span className="mt-1 block text-[11px] text-[#a85145]">{mensaje}</span>}
    </label>
  );
}

export const ENTRADA = "w-full rounded-xl border border-[#d9ded8] bg-white px-3.5 py-3 text-sm outline-none transition placeholder:text-[#a2aaa5] focus:border-[#548064] focus:ring-3 focus:ring-[#dce9df]";
