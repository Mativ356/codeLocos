// La primera vez (Historia B): subir la historia, confirmar columnas, ver el veredicto, revisar
// productos y aprender. Del diseño se quitan los escenarios simulados y los avances inventados.
import { useEffect, useRef, useState } from "react";
import { api, descarga, ErrorApi, type Empresa, type Panel } from "../api";
import { iniciales, type Usuario } from "../App";
import { fechaCorta, numero, plural } from "../formato";
import { Aviso, Boton, Brand, Cargando, Cifra, ErrorCaja, Etiqueta, Icon } from "../ui";
import Productos from "./Productos";
import Aprender from "./Aprender";

type Etapa = "vacio" | "subir" | "subiendo" | "columnas" | "revisando" | "veredicto" | "no_se_lee" | "productos" | "aprender";
const DATOS = ["fecha", "producto", "cantidad", "local", "categoria"] as const;
type Dato = (typeof DATOS)[number];
const NOMBRE_DATO: Record<Dato, string> = { fecha: "Fecha", producto: "Producto", cantidad: "Cantidad", local: "Local", categoria: "Categoría" };
type Asignacion = Record<Dato, string | null>;

type Archivo = {
  id: number;
  columnas: string[];
  columnas_propuestas: Asignacion;
  origen_propuesta: "ia" | "reglas" | null;
  columnas_excluidas: Array<{ columna: string; motivo: string }>;
  ia?: { usada: boolean; aviso: string | null };
  aviso_datos_personales?: string;
};

type FilaVista = { fila: number; fecha_original: string; fecha: string | null; producto: string; cantidad: number | null; local: string | null; categoria: string | null; problema: string | null };

export type Revision = {
  id: number;
  veredicto: "aprobado" | "aprobado_con_observaciones" | "rechazado";
  motivos: Array<{ codigo: string; texto: string }>;
  resumen: null | { desde: string; hasta: string; dias: number; semanas: number; productos: number; locales: number; lineas: number; lineas_usadas: number; lineas_sumadas: number; dias_sin_venta: number };
  problemas: Array<{ codigo: string; titulo: string; lineas: number; explicacion: string; ejemplo: { fila: number; valores: Record<string, string> }; descarga?: string }>;
  observaciones: Array<{ codigo: string; texto: string; dias?: number; etiqueta?: string }>;
  explicacion?: { texto: string; origen: "ia" | "reglas"; aviso: string | null };
  etiquetas?: Record<string, string>;
};

const MOTIVO_PERSONA: Record<string, string> = { rut: "parece RUT", correo: "parece correo", telefono: "parece teléfono" };

export default function PrimeraVez({ usuario, empresa, panel, recargar, salir }: { usuario: Usuario; empresa: Empresa; panel: Panel; recargar: () => void; salir: () => void }) {
  const inicial: Etapa = panel.paso === "revisar_productos" ? "productos" : panel.paso === "aprendiendo" || panel.paso === "fallo" ? "aprender" : panel.paso === "confirmar_columnas" ? "subiendo" : "vacio";
  const [etapa, setEtapa] = useState<Etapa>(inicial);
  const [nombreArchivo, setNombreArchivo] = useState("");
  const [archivo, setArchivo] = useState<Archivo | null>(null);
  const [asignacion, setAsignacion] = useState<Asignacion | null>(null);
  const [vista, setVista] = useState<FilaVista[] | null>(null);
  const [revision, setRevision] = useState<Revision | null>(null);
  const [error, setError] = useState<ErrorApi | null>(null);
  const entrada = useRef<HTMLInputElement>(null);

  // Si quedó un archivo sin revisar, se retoma donde estaba.
  useEffect(() => {
    if (panel.paso !== "confirmar_columnas" || !panel.archivo) return;
    api.get<Archivo>(`/ventas/archivos/${panel.archivo.id}`).then((a) => {
      setArchivo(a);
      setAsignacion(a.columnas_propuestas);
      setEtapa("columnas");
    }).catch((e) => { setError(e); setEtapa("subir"); });
  }, [panel]);

  // La vista previa cambia con la asignación (RF-009 de la 004).
  useEffect(() => {
    if (etapa !== "columnas" || !archivo || !asignacion) return;
    let vigente = true;
    api.post<{ filas: FilaVista[] }>(`/ventas/archivos/${archivo.id}/vista`, { asignacion })
      .then((r) => vigente && setVista(r.filas))
      .catch((e) => vigente && setError(e));
    return () => { vigente = false; };
  }, [etapa, archivo, asignacion]);

  async function subir(file: File) {
    setNombreArchivo(file.name);
    setError(null);
    setEtapa("subiendo");
    try {
      const a = await api.subir<Archivo>("/ventas/archivos", file);
      setArchivo(a);
      setAsignacion(a.columnas_propuestas);
      setVista(null);
      setEtapa("columnas");
    } catch (e) {
      setError(e as ErrorApi);
      setEtapa((e as ErrorApi).status === 400 ? "no_se_lee" : "subir");
    }
  }

  async function revisar() {
    if (!archivo || !asignacion) return;
    setError(null);
    setEtapa("revisando");
    try {
      setRevision(await api.post<Revision>(`/ventas/archivos/${archivo.id}/revision`, { asignacion }));
      setEtapa("veredicto");
    } catch (e) {
      setError(e as ErrorApi);
      setEtapa("columnas");
    }
  }

  const pasos: Array<[Etapa[], string]> = [
    [["subir", "subiendo", "no_se_lee"], "Subir ventas"],
    [["columnas"], "Confirmar columnas"],
    [["revisando", "veredicto"], "Revisar archivo"],
    [["productos"], "Revisar productos"],
    [["aprender"], "Preparar sugerencias"],
  ];
  const actual = pasos.findIndex(([etapas]) => etapas.includes(etapa));
  const plantilla = <a href={descarga("/ventas/plantilla.csv")} className="flex flex-1 items-center justify-center rounded-xl border border-[#dfe3dd] px-4 py-3 text-sm font-semibold text-[#526057]">Descargar plantilla</a>;

  return (
    <div className="min-h-screen bg-[#f5f6f2] text-[#1d2a23]">
      <header className="flex h-16 items-center justify-between border-b border-[#e1e5de] bg-white px-4 sm:px-7">
        <Brand/>
        <div className="flex items-center gap-3">
          <span className="hidden text-xs text-[#77827b] sm:inline">{empresa.nombre}</span>
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#d8a777] text-[10px] font-bold text-white">{iniciales(usuario.nombre)}</div>
          <button onClick={salir} className="text-xs font-semibold text-[#637068]">Salir</button>
        </div>
      </header>

      {etapa !== "vacio" && (
        <div className="border-b border-[#e2e6df] bg-white px-4 py-4 sm:px-7">
          <div className="mx-auto flex max-w-[900px] items-center">
            {pasos.map(([, etiqueta], i) => (
              <div key={etiqueta} className={`flex items-center ${i < pasos.length - 1 ? "flex-1" : ""}`}>
                <div className="flex items-center gap-2">
                  <span className={`flex h-6 w-6 items-center justify-center rounded-full text-[10px] font-bold ${i <= actual ? "bg-[#285f3d] text-white" : "bg-[#e9ece7] text-[#8a938e]"}`}>{i < actual ? <Icon name="check" size={13}/> : i + 1}</span>
                  <span className={`hidden text-xs font-semibold sm:inline ${i <= actual ? "text-[#31533d]" : "text-[#9aa19c]"}`}>{etiqueta}</span>
                </div>
                {i < pasos.length - 1 && <span className={`mx-2 h-px flex-1 sm:mx-4 ${i < actual ? "bg-[#659174]" : "bg-[#dfe3dd]"}`}/>}
              </div>
            ))}
          </div>
        </div>
      )}

      {etapa === "vacio" && (
        <main className="mx-auto max-w-[1080px] px-4 py-8 sm:px-7 sm:py-12">
          <p className="text-sm text-[#6f7b73]">Hola, {usuario.nombre.split(" ")[0]}</p>
          <h1 className="mt-1 text-3xl font-semibold tracking-[-0.04em] sm:text-4xl">Empecemos con tus ventas</h1>
          <p className="mt-3 max-w-[620px] text-sm leading-relaxed text-[#748078]">Tu empresa está lista, pero todavía no tenemos datos. Sube el archivo que descargas de tu caja para preparar tu primera sugerencia.</p>
          <div className="mt-8 grid gap-5 lg:grid-cols-[1.35fr_0.65fr]">
            <section className="rounded-3xl border border-[#d9e2d7] bg-[#edf4ea] p-6 sm:p-8">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#d8e9d7] text-[#285f3d]"><Icon name="database" size={23}/></div>
              <h2 className="mt-6 text-xl font-semibold tracking-tight">Sube tu primer archivo de ventas</h2>
              <p className="mt-2 max-w-[530px] text-sm leading-relaxed text-[#647368]">No necesitas ordenarlo ni cambiar nombres de columnas. Justo revisará el archivo contigo antes de usar cualquier dato.</p>
              <Boton className="mt-6" onClick={() => setEtapa("subir")}>Subir ventas <Icon name="arrow" size={16}/></Boton>
              <div className="mt-7 grid gap-3 border-t border-[#d5e1d3] pt-5 sm:grid-cols-3">
                {[["CSV o Excel (.xlsx)", "Tal como sale de tu caja"], [`Desde ${panel.requisitos.dias_minimos} días`, panel.requisitos.texto], ["Datos privados", "Solo para tu empresa"]].map(([titulo, texto]) => <div key={titulo}><p className="text-xs font-semibold text-[#354d3c]">{titulo}</p><p className="mt-1 text-[11px] text-[#7b877f]">{texto}</p></div>)}
              </div>
            </section>
            <aside className="rounded-3xl border border-[#e0e4de] bg-white p-6">
              <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#8b948e]">Para comenzar</p>
              <div className="mt-5 space-y-5">
                {([["check", "Empresa creada", empresa.nombre, true], ["database", "Ventas", "Aún no subidas", false], ["sparkles", "Primera sugerencia", "Esperando ventas", false]] as const).map(([icono, titulo, texto, hecho]) => <div key={titulo} className="flex gap-3"><span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${hecho ? "bg-[#e4f0e4] text-[#39724a]" : "bg-[#f1f2ef] text-[#9aa19c]"}`}><Icon name={icono} size={15}/></span><div><p className="text-sm font-semibold">{titulo}</p><p className="mt-0.5 text-xs text-[#8a938e]">{texto}</p></div></div>)}
              </div>
              <a href={descarga("/ventas/plantilla.csv")} className="mt-7 block w-full rounded-xl border border-[#dfe3dd] px-4 py-2.5 text-center text-xs font-semibold text-[#536159]">Descargar plantilla</a>
            </aside>
          </div>
          <section className="mt-6 rounded-3xl border border-[#e2e5df] bg-white p-6 opacity-70">
            <div className="mb-5 flex items-center gap-2 text-sm font-semibold text-[#657169]"><Icon name="lock" size={16}/> El resto del panel se habilitará cuando tus ventas estén aprobadas</div>
            <div className="grid gap-3 sm:grid-cols-3">{["Producción", "Resultados", "Datos de venta"].map((titulo) => <div key={titulo} className="h-24 rounded-2xl bg-[#f2f3f0] p-4"><p className="text-xs font-semibold text-[#9aa19c]">{titulo}</p></div>)}</div>
          </section>
        </main>
      )}

      {etapa === "subir" && (
        <main className="mx-auto max-w-[720px] px-4 py-10 sm:px-7 sm:py-14">
          <button onClick={() => setEtapa("vacio")} className="mb-5 text-xs font-semibold text-[#617068]">← Volver al panel</button>
          <h1 className="text-3xl font-semibold tracking-[-0.04em]">Sube tus ventas</h1>
          <p className="mt-2 text-sm text-[#748078]">Aceptamos CSV y Excel (.xlsx) con ventas por día o detalle de boletas. {panel.requisitos.texto}</p>
          <label className="mt-8 flex min-h-[270px] cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed border-[#bfcdbf] bg-white px-6 text-center transition hover:border-[#5f886a] hover:bg-[#fbfcf9]"
            onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const f = e.dataTransfer.files?.[0]; if (f) subir(f); }}>
            <input ref={entrada} data-testid="archivo-historia" type="file" accept=".csv,.xlsx,.xls" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) subir(f); e.target.value = ""; }}/>
            <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#e8f1e6] text-[#316844]"><Icon name="download" size={24} className="rotate-180"/></span>
            <p className="mt-5 text-base font-semibold">Arrastra tu archivo aquí</p>
            <p className="mt-1 text-xs text-[#8a938e]">o haz clic para buscarlo en tu computador</p>
            <span className="mt-5 rounded-xl border border-[#d9ded8] bg-white px-4 py-2 text-xs font-semibold">Elegir archivo</span>
          </label>
          <ErrorCaja error={error}/>
          <div className="mt-5 flex">{plantilla}</div>
        </main>
      )}

      {etapa === "subiendo" && (
        <main className="mx-auto flex max-w-[620px] flex-col items-center px-4 py-20 text-center sm:px-7">
          <div className="relative flex h-20 w-20 items-center justify-center"><span className="absolute inset-0 animate-spin rounded-full border-2 border-[#dfe9dd] border-t-[#2f6b43]"/><Icon name="download" size={27} className="rotate-180 text-[#2f6b43]"/></div>
          <h1 className="mt-7 text-2xl font-semibold tracking-tight">{nombreArchivo ? "Subiendo tu archivo" : "Retomando tu archivo"}</h1>
          <p className="mt-2 max-w-[430px] text-sm text-[#748078]">No cierres esta ventana. Leemos el archivo y proponemos qué columna es cada dato.</p>
          {nombreArchivo && <p className="mt-6 text-xs font-semibold text-[#4e7258]">{nombreArchivo}</p>}
        </main>
      )}

      {etapa === "no_se_lee" && (
        <main className="mx-auto max-w-[680px] px-4 py-12 sm:px-7 sm:py-16">
          <div className="rounded-3xl border border-[#ecd8d4] bg-white p-6 sm:p-8">
            <span className="flex h-12 w-12 items-center justify-center rounded-full bg-[#f6e8e5] text-[#a94f43]"><Icon name="close" size={22}/></span>
            <p className="mt-5 text-xs font-bold uppercase tracking-[0.12em] text-[#a5675e]">No pudimos leer el archivo</p>
            <h1 className="mt-2 text-2xl font-semibold tracking-tight">{error?.message}</h1>
            <p className="mt-3 text-sm leading-relaxed text-[#707c75]">No se guardó ningún dato de este archivo.</p>
            {Array.isArray(error?.datos.que_hacer) && (
              <div className="mt-6 rounded-2xl bg-[#faf5f3] p-4">
                <p className="text-xs font-semibold text-[#704c46]">Qué puedes hacer</p>
                <ul className="mt-3 space-y-2 text-xs leading-relaxed text-[#806c68]">{(error!.datos.que_hacer as string[]).map((t) => <li key={t}>• {t}</li>)}</ul>
              </div>
            )}
            <div className="mt-7 flex flex-col gap-2 sm:flex-row"><Boton className="flex-1" onClick={() => setEtapa("subir")}>Subir otro archivo</Boton>{plantilla}</div>
          </div>
        </main>
      )}

      {etapa === "columnas" && archivo && asignacion && (
        <main className="mx-auto max-w-[950px] px-4 py-10 sm:px-7">
          <p className="text-xs font-semibold text-[#66806e]">{nombreArchivo}</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">Confirma tus columnas</h1>
          <p className="mt-2 text-sm text-[#748078]">Corrige algo solo si no coincide. Fecha, producto y cantidad son obligatorias.</p>
          <div className="mt-5 flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-[#e7eee5] px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-[#5a705f]">{archivo.origen_propuesta === "ia" ? "Propuesta por IA" : "Propuesta por nombre de columna"}</span>
            {archivo.ia?.aviso && <span className="text-[11px] text-[#7b867f]">{archivo.ia.aviso}</span>}
          </div>
          {archivo.columnas_excluidas.length > 0 && (
            <div className="mt-3"><Aviso tono="ambar" icono="lock">Estas columnas parecen datos de personas y no se propusieron: {archivo.columnas_excluidas.map((c) => `«${c.columna}» (${MOTIVO_PERSONA[c.motivo] ?? c.motivo})`).join(", ")}. Puedes asignarlas igual si no lo son.</Aviso></div>
          )}
          <div className="mt-5 overflow-hidden rounded-2xl border border-[#dfe3dd] bg-white">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] text-left text-xs">
                <thead className="bg-[#f5f7f3] text-[#77827b]"><tr>{DATOS.map((dato) => (
                  <th key={dato} className="p-4"><span className="block text-[9px] font-bold uppercase tracking-wider text-[#9ba29d]">Usar como {NOMBRE_DATO[dato]}</span>
                    <select aria-label={NOMBRE_DATO[dato]} value={asignacion[dato] ?? ""} onChange={(e) => setAsignacion({ ...asignacion, [dato]: e.target.value || null })} className="mt-2 w-full rounded-lg border border-[#d8ded7] bg-white px-2 py-2 font-semibold text-[#35443b]">
                      <option value="">— no está —</option>{archivo.columnas.map((c) => <option key={c} value={c}>{c}</option>)}
                    </select></th>))}<th className="p-4 text-[9px] font-bold uppercase tracking-wider text-[#9ba29d]">Se usa</th></tr></thead>
                <tbody className="text-[#59665e]">{(vista ?? []).map((f) => (
                  <tr key={f.fila} className="border-t border-[#ecefeb]">
                    <td className="p-4">{f.fecha_original}</td><td className="p-4">{f.producto}</td><td className="p-4">{numero(f.cantidad, 2)}</td><td className="p-4">{f.local ?? "—"}</td><td className="p-4">{f.categoria ?? "—"}</td>
                    <td className="p-4">{f.problema ? <span className="text-[#a85145]">{f.problema}</span> : <Icon name="check" size={14} className="text-[#3f794f]"/>}</td>
                  </tr>))}</tbody>
              </table>
              {vista === null && <Cargando texto="Leyendo las primeras filas…"/>}
            </div>
          </div>
          <div className="mt-4"><Aviso>Todavía no corregimos ni descartamos nada. {archivo.aviso_datos_personales ?? ""}</Aviso></div>
          <ErrorCaja error={error}/>
          <div className="mt-6 flex justify-between"><Boton tipo="texto" onClick={() => setEtapa("subir")}>Cambiar archivo</Boton><Boton onClick={revisar}>Analizar archivo <Icon name="arrow" size={16}/></Boton></div>
        </main>
      )}

      {etapa === "revisando" && (
        <main className="mx-auto max-w-[680px] px-4 py-14 text-center sm:px-7 sm:py-20">
          <span className="relative mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-[#e7f0e4] text-[#2f6b43]"><Icon name="sparkles" size={26}/><span className="absolute -right-1 -top-1 h-3 w-3 animate-ping rounded-full bg-[#6f9b79]"/></span>
          <h1 className="mt-6 text-2xl font-semibold tracking-tight">Revisando la calidad de tus datos</h1>
          <p className="mt-2 text-sm text-[#748078]">Buscamos problemas sin modificar ninguna línea.</p>
          <div className="mt-8 overflow-hidden rounded-2xl border border-[#dfe4dd] bg-white text-left">
            {["Lee cada fecha y cada cantidad", "Separa las líneas que no se pueden usar y dice por qué", "Suma las ventas por día, local y producto", "Mide cuántos días de historia hay"].map((texto) => <div key={texto} className="flex items-center gap-3 border-b border-[#edf0eb] px-5 py-4 last:border-0"><span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#e8eee5] text-[#4e7559]"><Icon name="search" size={14}/></span><span className="flex-1 text-sm font-medium">{texto}</span></div>)}
          </div>
        </main>
      )}

      {etapa === "veredicto" && revision && <Veredicto revision={revision} plantilla={plantilla} otroArchivo={() => setEtapa("subir")} seguir={() => setEtapa("productos")}/>}

      {etapa === "productos" && <Productos alConfirmar={() => setEtapa("aprender")}/>}
      {etapa === "aprender" && <Aprender alTerminar={recargar} primeraVez/>}
    </div>
  );
}

function Veredicto({ revision, plantilla, otroArchivo, seguir }: { revision: Revision; plantilla: React.ReactNode; otroArchivo: () => void; seguir: () => void }) {
  const rechazado = revision.veredicto === "rechazado";
  const r = revision.resumen;
  const et = revision.etiquetas ?? {};
  return (
    <main className="mx-auto max-w-[760px] px-4 py-10 sm:px-7 sm:py-14">
      <div className={`rounded-3xl border bg-white p-6 sm:p-8 ${rechazado ? "border-[#ead4d0]" : "border-[#cfe0ce]"}`}>
        <span className={`flex h-12 w-12 items-center justify-center rounded-full ${rechazado ? "bg-[#f6e7e4] text-[#a74e43]" : "bg-[#e2f1e2] text-[#317047]"}`}><Icon name={rechazado ? "close" : "check"} size={22}/></span>
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold tracking-tight">{rechazado ? "Este archivo todavía no sirve" : "Tu archivo sirve"}</h1>
          <span data-testid="veredicto" className={`rounded-full px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide ${rechazado ? "bg-[#f6e7e4] text-[#9c5148]" : revision.veredicto === "aprobado" ? "bg-[#e5f1e4] text-[#39704a]" : "bg-[#f5eadc] text-[#986039]"}`}>{rechazado ? "Rechazado" : revision.veredicto === "aprobado" ? "Aprobado" : "Con observaciones"}</span>
        </div>
        <p className="mt-2 text-sm leading-relaxed text-[#6f7c74]">{rechazado ? "Podemos leerlo, pero no tiene lo necesario para calcular una producción confiable. No guardamos sus datos." : "Podemos preparar sugerencias con estos datos. No modificamos ninguna línea del archivo."}</p>

        {revision.explicacion && (
          <div className="mt-6 rounded-2xl bg-[#eef4ec] p-5">
            <div className="flex items-center gap-2 text-sm font-semibold text-[#31573d]"><Icon name="sparkles" size={17}/> En palabras</div>
            <p data-testid="explicacion" className="mt-2 text-sm leading-relaxed text-[#5f7165]">{revision.explicacion.texto}</p>
            {revision.explicacion.aviso && <p className="mt-2 text-[11px] text-[#7b867f]">{revision.explicacion.aviso}</p>}
          </div>
        )}

        {r && (
          <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {([[r.dias, "días", "resumen.dias"], [r.productos, "productos", "resumen.productos"], [r.locales, r.locales === 1 ? "local" : "locales", "resumen.locales"], [r.lineas_usadas, "líneas útiles", "resumen.lineas_usadas"]] as const).map(([valor, etiqueta, clave]) => (
              <div key={clave} className="rounded-2xl bg-[#f5f7f3] p-4"><p className="text-xl font-semibold"><Cifra valor={valor} decimales={0} etiqueta={et[clave] ?? "medido"}/></p><p className="mt-1 text-[11px] text-[#89928d]">{etiqueta}</p></div>
            ))}
          </div>
        )}

        {revision.motivos.length > 0 && (
          <div className="mt-6 space-y-3">{revision.motivos.map((m, i) => (
            <div key={m.codigo} className={`rounded-2xl border p-5 ${rechazado ? "border-[#ead9d5] bg-[#fcf7f5]" : "border-[#eadfce] bg-[#fcf7ef]"}`}><div className="flex items-start gap-3"><span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold ${rechazado ? "bg-[#f2ddd8] text-[#a55045]" : "bg-[#f4e4d2] text-[#a45b2d]"}`}>{i + 1}</span><p className="text-sm leading-relaxed text-[#65443f]">{m.texto}</p></div></div>
          ))}</div>
        )}

        {revision.problemas.length > 0 && (
          <div className="mt-6 space-y-3">{revision.problemas.map((p) => (
            <div key={p.codigo} className="rounded-2xl border border-[#eadfce] bg-[#fcf7ef] p-4"><div className="flex gap-3"><Icon name="warning" size={18} className="shrink-0 text-[#c0703f]"/><div className="flex-1">
              <div className="flex flex-wrap items-center justify-between gap-2"><p className="text-sm font-semibold text-[#674a35]">{p.titulo}</p><span className="text-[10px] font-semibold text-[#9a755d]"><Cifra valor={p.lineas} decimales={0} unidad={p.lineas === 1 ? "línea" : "líneas"} etiqueta="medido"/></span></div>
              <p className="mt-1 text-xs leading-relaxed text-[#8b7464]">{p.explicacion}</p>
              <div className="mt-3 flex flex-wrap gap-2"><span className="rounded-lg bg-white px-2.5 py-1.5 text-[10px] font-medium text-[#6f5b4d]">Fila {p.ejemplo.fila} · {Object.values(p.ejemplo.valores).join(" · ")}</span>{p.descarga && <a href={`${p.descarga}`} className="text-[10px] font-bold text-[#8c5b3d]">Descargar las líneas</a>}</div>
            </div></div></div>
          ))}</div>
        )}

        {revision.observaciones.length > 0 && (
          <div className="mt-6 space-y-3">{revision.observaciones.map((o) => (
            <div key={o.codigo} className="rounded-2xl border border-[#e1e5df] bg-[#f7f8f5] p-4"><div className="flex gap-3"><Icon name="database" size={17} className="shrink-0 text-[#738078]"/><p className="text-xs leading-relaxed text-[#6d7871]">{o.texto} <Etiqueta tipo={o.etiqueta}/></p></div></div>
          ))}</div>
        )}

        {!rechazado && revision.problemas.length === 0 && revision.motivos.length === 0 && <div className="mt-6 flex items-center gap-3 rounded-2xl bg-[#edf5eb] p-4 text-sm text-[#3d6247]"><Icon name="check" size={18}/> No encontramos líneas problemáticas.</div>}

        {rechazado
          ? <div className="mt-7 flex flex-col gap-2 sm:flex-row"><Boton className="flex-1" onClick={otroArchivo}>Subir archivo corregido</Boton>{plantilla}</div>
          : <Boton className="mt-7 w-full" onClick={seguir}>Continuar y revisar productos <Icon name="arrow" size={16}/></Boton>}
        {r && <p className="mt-4 text-center text-[11px] text-[#929a95]">{plural(r.lineas, "línea leída", "líneas leídas")} · del {fechaCorta(r.desde)} al {fechaCorta(r.hasta)}</p>}
      </div>
    </main>
  );
}
