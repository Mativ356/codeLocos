// «Inicio»: qué sigue, según `GET /api/panel`. Sin cifras propias: solo el paso y las fechas de la API.
import type { Empresa, Panel } from "../api";
import type { Usuario } from "../App";
import { fechaLarga } from "../formato";
import { Aviso, Boton, Etiqueta, Icon, type IconName } from "../ui";

type Vista = "inicio" | "produccion" | "resultados" | "datos";

export default function Inicio({ usuario, empresa, panel, ir }: { usuario: Usuario; empresa: Empresa; panel: Panel; ir: (v: Vista) => void }) {
  const siguiente: Record<string, [IconName, string, string, Vista | null, string]> = {
    aprobar: ["calendar", `Aprueba la producción del ${fechaLarga(panel.fecha)}`, "Revisa la sugerencia, cambia lo que haga falta y apruébala.", "produccion", "Ir a producción"],
    cerrar_dia: ["check", `Cierra el ${fechaLarga(panel.fecha)}`, "Sube las ventas del día para ver cómo resultó y preparar el día siguiente.", "produccion", "Cerrar el día"],
    aprendiendo: ["sparkles", "Justo está aprendiendo", "Con el último cierre se está preparando la próxima sugerencia.", "produccion", "Ver avance"],
    fallo: ["warning", "No se pudo preparar la sugerencia", "Puedes reintentarlo desde Producción.", "produccion", "Ir a producción"],
  };
  const [icono, titulo, texto, destino, boton] = siguiente[panel.paso] ?? ["home", "Todo al día", "", null, ""];

  return (
    <>
      <p className="text-sm text-[#6f7b73]">Hola, {usuario.nombre.split(" ")[0]}</p>
      <h1 className="mt-1 text-[30px] font-semibold tracking-[-0.035em] text-[#17261e]">{empresa.nombre}</h1>
      <div className="mt-7 grid gap-5 lg:grid-cols-[1.35fr_0.65fr]">
        <section className="rounded-3xl border border-[#d9e2d7] bg-[#edf4ea] p-6 sm:p-8">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#d8e9d7] text-[#285f3d]"><Icon name={icono} size={23}/></div>
          <p className="mt-6 text-xs font-bold uppercase tracking-[0.12em] text-[#64806c]">Lo que sigue</p>
          <h2 data-testid="lo-que-sigue" className="mt-1 text-xl font-semibold tracking-tight">{titulo}</h2>
          {texto && <p className="mt-2 max-w-[530px] text-sm leading-relaxed text-[#647368]">{texto}</p>}
          {destino && <Boton className="mt-6" onClick={() => ir(destino)}>{boton} <Icon name="arrow" size={16}/></Boton>}
        </section>
        <aside className="rounded-3xl border border-[#e0e4de] bg-white p-6">
          <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#8b948e]">Tu empresa</p>
          <div className="mt-5 space-y-4 text-sm">
            {empresa.locales.map((l) => <div key={l.nombre} className="flex gap-3"><span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#e4f0e4] text-[#39724a]"><Icon name="home" size={15}/></span><div><p className="font-semibold">Local {l.nombre}</p><p className="mt-0.5 text-xs text-[#8a938e]">{l.abre} a {l.cierra}</p></div></div>)}
            {empresa.costos && <p className="text-xs leading-relaxed text-[#6d7871]">Costos: {empresa.costos.escenario} ({empresa.costos.texto}) <Etiqueta tipo={empresa.costos.etiqueta}/></p>}
          </div>
          {panel.ultimo_cierre && <button onClick={() => ir("resultados")} className="mt-6 w-full rounded-xl border border-[#dfe3dd] px-4 py-2.5 text-xs font-semibold text-[#536159]">Ver cómo resultó el {fechaLarga(panel.ultimo_cierre.fecha)}</button>}
        </aside>
      </div>
      {panel.avisos.length > 0 && <div className="mt-5 space-y-2">{panel.avisos.map((a) => <Aviso key={a} tono="ambar" icono="warning">{a}</Aviso>)}</div>}
    </>
  );
}
