// «Cierre del día», 2 pasos (Historia D). El archivo es el real de la caja; lo deducido (vendido,
// sobró, se agotó) lo calcula la API y aquí solo se muestra.
import { useEffect, useState } from "react";
import { api, ErrorApi, type Opcion, type Opciones } from "../api";
import { fechaLarga, numero, plural } from "../formato";
import { Aviso, Boton, Cifra, ErrorCaja, Etiqueta, Icon } from "../ui";

export type FilaCierre = {
  producto: { id: number | null; nombre: string }; local: { id: number; nombre: string }; categoria: string | null;
  tipo: string; nuevo: boolean; sugerida: number | null; aprobada: number | null; producido: number | null;
  producido_corregido: boolean; vendido: { valor: number; etiqueta: string }; vendido_origen: string;
  sobro: number | null; estado: string | null; acerto: string | null; cambiada?: boolean; motivo?: string | null;
};
type Borrador = { fecha: string; otra_vez: boolean; no_abrio: boolean; productos: FilaCierre[]; productos_nuevos: string[]; etiquetas: Record<string, string>; avisos: string[] };
type ArchivoCierre = {
  id: number; fecha: string; faltan_columnas: boolean; mensaje?: string; columnas?: string[]; asignacion: Record<string, string | null>;
  lineas_del_dia?: number; otras_fechas?: { lineas: number; fechas: string[] }; problemas?: Array<{ codigo: string; titulo: string; lineas: number }>; productos_nuevos?: string[];
};

export const ESTADOS: Record<string, [string, string]> = {
  quedo_bien: ["Quedó bien", "bg-[#e5f1e4] text-[#39704a]"],
  sobro: ["Sobró", "bg-[#f8eee3] text-[#95603c]"],
  se_agoto: ["Se agotó", "bg-[#f5e7e4] text-[#9a5046]"],
  no_se_produjo: ["No se produjo", "bg-[#f1f2ef] text-[#6d7871]"],
  revisar_datos: ["Revisar datos", "bg-[#faf1e8] text-[#9b6038]"],
  no_abrio: ["No abrió", "bg-[#f1f2ef] text-[#6d7871]"],
};
export function EstadoChip({ estado }: { estado: string | null }) {
  const [texto, clase] = (estado && ESTADOS[estado]) || ["Sin estado", "bg-[#f1f2ef] text-[#8a938e]"];
  return <span className={`rounded-full px-2 py-0.5 text-[9px] font-bold uppercase ${clase}`}>{texto}</span>;
}

const DATOS = ["fecha", "producto", "cantidad", "local", "categoria"];
const clave = (f: FilaCierre) => `${f.local.id}|${f.producto.id ?? f.producto.nombre}`;

export default function Cierre({ fecha, cerrar, alGuardar }: { fecha: string; cerrar: () => void; alGuardar: () => void }) {
  const [paso, setPaso] = useState<1 | 2>(1);
  const [noAbrio, setNoAbrio] = useState(false);
  const [archivo, setArchivo] = useState<ArchivoCierre | null>(null);
  const [nombre, setNombre] = useState("");
  const [produjo, setProdujo] = useState<boolean | null>(null);
  const [borrador, setBorrador] = useState<Borrador | null>(null);
  const [producido, setProducido] = useState<Record<string, string>>({});
  const [motivos, setMotivos] = useState<Opcion[]>([]);
  const [diaRaro, setDiaRaro] = useState<string | null>(null);
  const [error, setError] = useState<ErrorApi | null>(null);
  const [ocupado, setOcupado] = useState(false);

  useEffect(() => {
    api.get<Opciones>("/opciones").then((o) => setMotivos(o.motivos_dia_raro)).catch(() => undefined);
  }, []);

  async function trabajar(hacer: () => Promise<void>) {
    setOcupado(true);
    setError(null);
    try {
      await hacer();
    } catch (e) {
      setError(e as ErrorApi);
    } finally {
      setOcupado(false);
    }
  }

  const subir = (file: File) => trabajar(async () => {
    setNombre(file.name);
    setArchivo(null);
    setArchivo(await api.subir<ArchivoCierre>("/cierre/archivo", file));
  });
  const asignar = () => trabajar(async () => {
    if (archivo) setArchivo(await api.post<ArchivoCierre>(`/cierre/archivo/${archivo.id}/asignacion`, { asignacion: archivo.asignacion }));
  });

  function cuerpo() {
    const correcciones = produjo === false && borrador
      ? borrador.productos.filter((f) => producido[clave(f)] !== undefined && producido[clave(f)].trim() !== "")
        .map((f) => ({ local: f.local.id, producto: f.producto.id ?? f.producto.nombre, producido: Number(producido[clave(f)].replace(",", ".")) }))
      : [];
    return noAbrio ? { no_abrio: true } : { archivo: archivo?.id, no_abrio: false, produjo_lo_aprobado: produjo, correcciones };
  }
  const deducir = () => trabajar(async () => {
    setBorrador(await api.post<Borrador>("/cierre/deducir", cuerpo()));
    setPaso(2);
  });
  const guardar = () => trabajar(async () => {
    await api.post("/cierre", { ...cuerpo(), dia_raro: diaRaro });
    alGuardar();
  });

  const listoArchivo = archivo && !archivo.faltan_columnas;
  const puedeDeducir = noAbrio || (listoArchivo && produjo !== null);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#102018]/35 p-3 backdrop-blur-[2px]">
      <div role="dialog" aria-label="Cierre del día" className="max-h-[94vh] w-full max-w-[760px] overflow-y-auto rounded-3xl bg-[#fbfcf9] p-5 shadow-2xl sm:p-7">
        <div className="flex items-center justify-between"><div><p className="text-[10px] font-bold uppercase tracking-[0.12em] text-[#718078]">Cierre del día · {fechaLarga(fecha)}</p><h2 className="mt-1 text-2xl font-semibold tracking-tight">{paso === 1 ? "¿Qué pasó ese día?" : "Así resultó el día"}</h2></div><button onClick={cerrar} aria-label="Cerrar" className="rounded-lg p-2 text-[#7f8983] hover:bg-[#eef0eb]"><Icon name="close"/></button></div>

        {paso === 1 ? (
          <>
            <label className="mt-5 flex items-center gap-2 text-xs font-semibold text-[#5f6c64]"><input type="checkbox" checked={noAbrio} onChange={(e) => setNoAbrio(e.target.checked)} className="h-4 w-4 accent-[#285f3d]"/> El local no abrió ese día</label>
            {!noAbrio && (
              <>
                <div className="mt-4 rounded-2xl border border-[#dfe4dd] bg-white p-5">
                  <div className="flex items-center gap-3"><span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e8f0e5] text-[#386b47]"><Icon name="database" size={19}/></span><div className="flex-1"><p className="text-sm font-semibold">Ventas del día</p><p className="mt-0.5 text-xs text-[#87918b]">El archivo que entrega tu caja al cerrar, con las ventas del {fechaLarga(fecha)}</p></div>{listoArchivo && <span className="rounded-full bg-[#e7f2e6] px-2.5 py-1 text-[9px] font-bold text-[#3e734d]">LISTO</span>}</div>
                  <label className="mt-4 flex cursor-pointer items-center justify-between rounded-xl border border-dashed border-[#c9d5c8] bg-[#f5f7f3] px-4 py-3 hover:border-[#5f886a]">
                    <div><p className="text-xs font-semibold">{nombre || "Elegir archivo (CSV o Excel)"}</p>
                      {listoArchivo && <p className="mt-0.5 text-[10px] text-[#929a95]"><Cifra valor={archivo.lineas_del_dia} decimales={0} unidad="líneas del día" etiqueta="medido"/>{archivo.otras_fechas && archivo.otras_fechas.lineas > 0 ? ` · ${plural(archivo.otras_fechas.lineas, "línea", "líneas")} de otra fecha no se usan` : ""}</p>}
                    </div>
                    <input data-testid="archivo-cierre" type="file" accept=".csv,.xlsx" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) subir(f); e.target.value = ""; }}/>
                    {listoArchivo ? <Icon name="check" size={17} className="text-[#3f794f]"/> : <Icon name="download" size={17} className="rotate-180 text-[#6f7b73]"/>}
                  </label>
                  {archivo?.faltan_columnas && (
                    <div className="mt-4 rounded-xl bg-[#faf5ee] p-4">
                      <p className="text-xs text-[#70513b]">{archivo.mensaje}</p>
                      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">{DATOS.map((dato) => (
                        <label key={dato} className="text-[10px] font-semibold uppercase text-[#8d9690]">{dato}
                          <select value={archivo.asignacion[dato] ?? ""} onChange={(e) => setArchivo({ ...archivo, asignacion: { ...archivo.asignacion, [dato]: e.target.value || null } })} className="mt-1 w-full rounded-lg border border-[#d8ded7] bg-white px-1.5 py-1.5 text-xs normal-case text-[#35443b]"><option value="">— no está —</option>{archivo.columnas?.map((c) => <option key={c} value={c}>{c}</option>)}</select>
                        </label>))}</div>
                      <Boton className="mt-3" tipo="secundario" disabled={ocupado} onClick={asignar}>Usar estas columnas</Boton>
                    </div>
                  )}
                  {listoArchivo && (archivo.problemas?.length ?? 0) > 0 && <div className="mt-3 space-y-1">{archivo.problemas!.map((p) => <p key={p.codigo} className="text-[11px] text-[#8b7464]">• {p.titulo}: <Cifra valor={p.lineas} decimales={0} unidad={p.lineas === 1 ? "línea" : "líneas"} etiqueta="medido"/> no se usan</p>)}</div>}
                  {listoArchivo && (archivo.productos_nuevos?.length ?? 0) > 0 && <p className="mt-2 text-[11px] text-[#4f5f8f]">Productos nuevos: {archivo.productos_nuevos!.join(", ")}. Quedan para confirmar su duración.</p>}
                </div>
                <div className="mt-4 rounded-2xl border border-[#dfe4dd] bg-white p-5">
                  <p className="text-sm font-semibold">¿Produjiste lo que habías aprobado?</p>
                  <p className="mt-1 text-xs text-[#7b867f]">Con una sola respuesta podemos deducir lo vendido, lo que sobró y lo que se agotó.</p>
                  <div className="mt-4 grid grid-cols-2 gap-2">
                    {([[true, "Sí, produje eso"], [false, "No, hubo cambios"]] as const).map(([valor, texto]) => <button key={texto} onClick={() => setProdujo(valor)} className={`rounded-xl px-4 py-3 text-sm font-semibold ${produjo === valor ? "border-2 border-[#477658] bg-[#edf5ec] text-[#315d3d]" : "border border-[#dfe3dd] text-[#66736b]"}`}>{texto}</button>)}
                  </div>
                  {produjo === false && <p className="mt-3 text-[11px] text-[#7b867f]">En el paso siguiente escribes lo que produjiste de verdad en los productos que cambiaron.</p>}
                </div>
              </>
            )}
            <div className="mt-4"><Aviso><strong className="font-semibold">Justo hará las cuentas.</strong> Lo que sobró es lo producido menos lo vendido. Si se vendió todo, lo marcará como agotado.</Aviso></div>
            <ErrorCaja error={error}/>
            <Boton className="mt-6 w-full" disabled={!puedeDeducir || ocupado} onClick={deducir}>Revisar cierre deducido <Icon name="arrow" size={16}/></Boton>
          </>
        ) : borrador && (
          <>
            {borrador.otra_vez && <div className="mt-4"><Aviso tono="ambar" icono="warning">Este día ya estaba cerrado: al guardar se reemplaza el cierre anterior.</Aviso></div>}
            <div className="mt-5 overflow-hidden rounded-2xl border border-[#dfe4dd] bg-white">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[620px] text-left text-xs">
                  <thead className="bg-[#f7f8f5] text-[10px] font-bold uppercase tracking-wider text-[#8d9690]"><tr><th className="px-4 py-3">Producto</th><th className="px-3 py-3 text-right">Aprobado</th><th className="px-3 py-3 text-right">Producido</th><th className="px-3 py-3 text-right">Vendido</th><th className="px-3 py-3 text-right">Sobró</th><th className="px-4 py-3">Estado</th></tr></thead>
                  <tbody>{borrador.productos.map((f) => (
                    <tr key={clave(f)} className="border-t border-[#edf0eb]">
                      <td className="px-4 py-2.5"><p className="font-semibold">{f.producto.nombre}{f.nuevo && <span className="ml-1 text-[9px] font-bold uppercase text-[#4f5f8f]">nuevo</span>}</p><p className="text-[10px] text-[#9aa19c]">Local {f.local.nombre}{f.tipo === "varios_dias" ? " · varios días" : ""}</p></td>
                      <td className="px-3 py-2.5 text-right">{numero(f.aprobada)}</td>
                      <td className="px-3 py-2.5 text-right">{produjo === false && !borrador.no_abrio
                        ? <input aria-label={`Producido de ${f.producto.nombre}`} value={producido[clave(f)] ?? ""} placeholder={f.producido == null ? "—" : String(f.producido)} onChange={(e) => setProducido({ ...producido, [clave(f)]: e.target.value })} inputMode="decimal" className="w-16 rounded-md border border-[#dce1da] px-1.5 py-1 text-right"/>
                        : numero(f.producido)}</td>
                      <td className="px-3 py-2.5 text-right"><Cifra valor={f.vendido.valor} etiqueta={f.vendido.etiqueta}/></td>
                      <td className="px-3 py-2.5 text-right">{numero(f.sobro)}</td>
                      <td className="px-4 py-2.5"><EstadoChip estado={f.estado}/></td>
                    </tr>))}</tbody>
                </table>
              </div>
            </div>
            {produjo === false && !borrador.no_abrio && <Boton className="mt-3" tipo="secundario" disabled={ocupado} onClick={deducir}>Volver a calcular con lo producido</Boton>}
            <p className="mt-3 text-[10px] text-[#8a938e]">Producido, vendido y sobró: <Etiqueta tipo={borrador.etiquetas.sobro ?? "medido"}/> · «Se agotó»: <Etiqueta tipo={borrador.etiquetas.se_agoto ?? "estimado"}/> · «Quedó bien» si sobró hasta el 10 % de lo producido: <Etiqueta tipo={borrador.etiquetas.umbral_quedo_bien ?? "supuesto"}/></p>
            {borrador.avisos.length > 0 && <div className="mt-4 space-y-2">{borrador.avisos.map((a) => <Aviso key={a} tono="gris" icono="help">{a}</Aviso>)}</div>}
            <div className="mt-4 rounded-2xl border border-[#e1e5df] bg-white p-4"><p className="text-sm font-semibold">¿Fue un día fuera de lo normal?</p><div className="mt-3 flex flex-wrap gap-2">
              {[{ codigo: "", nombre: "No, fue normal" }, ...motivos].map((m) => <button key={m.codigo} onClick={() => setDiaRaro(m.codigo || null)} className={`rounded-full border px-3 py-1.5 text-[10px] font-semibold ${(diaRaro ?? "") === m.codigo ? "border-[#557f61] bg-[#edf4eb] text-[#315c3d]" : "border-[#dfe3dd] text-[#748078]"}`}>{m.nombre}</button>)}
            </div></div>
            <ErrorCaja error={error}/>
            <div className="mt-6 flex flex-col gap-2 sm:flex-row"><Boton tipo="secundario" onClick={() => setPaso(1)}>Volver</Boton><Boton className="flex-1" disabled={ocupado} onClick={guardar}>Guardar cierre del día <Icon name="check" size={16}/></Boton></div>
          </>
        )}
      </div>
    </div>
  );
}
