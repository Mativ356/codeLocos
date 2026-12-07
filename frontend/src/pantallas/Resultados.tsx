// «Así resultó el día» (Historia D): solo lee lo que guardó el cierre (`GET /api/resultados`).
// Sin la hora en que se agotó cada producto: el archivo de la caja no la trae.
import { useEffect, useState } from "react";
import { api, ErrorApi } from "../api";
import { fechaLarga, numero, plural } from "../formato";
import { Aviso, Cargando, Cifra, ErrorCaja, Etiqueta, Icon } from "../ui";
import { EstadoChip, type FilaCierre } from "./Cierre";

type Resultado = {
  fecha: string; no_abrio: boolean; produjo_lo_aprobado: boolean | null; dia_raro: string | null;
  resumen: { quedaron_bien: number; sobraron: number; se_agotaron: number; no_se_produjo: number; revisar_datos: number; sin_estado: number; total_sobro: number };
  destacados: { mas_sobraron: FilaCierre[]; se_agotaron: FilaCierre[] };
  productos: FilaCierre[];
  aviso_motor: string;
  etiquetas: Record<string, string>;
};

const ACERTO: Record<string, string> = { sugerencia: "Acertó la sugerencia", cambio: "Acertó tu cambio", las_dos_igual: "Las dos igual", no_se_sabe: "No se sabe" };

export default function Resultados() {
  const [datos, setDatos] = useState<Resultado | null>(null);
  const [error, setError] = useState<ErrorApi | null>(null);
  useEffect(() => {
    api.get<Resultado>("/resultados").then(setDatos).catch(setError);
  }, []);

  if (error?.error === "sin_cierre") return <Vacio texto={error.message}/>;
  if (error) return <ErrorCaja error={error}/>;
  if (!datos) return <Cargando texto="Cargando los resultados…"/>;
  const r = datos.resumen;
  const fila = (f: FilaCierre) => (
    <div key={`${f.local.id}-${f.producto.nombre}`} className="flex items-center gap-3 border-b border-[#edf0eb] p-4 last:border-0">
      <div className="min-w-0 flex-1"><div className="flex items-center gap-2"><p className="truncate text-sm font-semibold">{f.producto.nombre}</p><EstadoChip estado={f.estado}/></div><p className="mt-1 text-[11px] text-[#818b85]">Local {f.local.nombre}{f.cambiada && f.motivo ? ` · cambiada (${f.motivo.replace(/_/g, " ")})` : ""}{f.acerto ? ` · ${ACERTO[f.acerto] ?? f.acerto}` : ""}</p></div>
      <div className="flex gap-5 text-center"><div><p className="text-xs font-semibold">{numero(f.producido)}</p><p className="text-[9px] text-[#9aa19c]">producido</p></div><div><p className="text-xs font-semibold">{numero(f.vendido.valor)}</p><p className="text-[9px] text-[#9aa19c]">vendido</p></div><div><p className="text-xs font-semibold">{numero(f.sobro)}</p><p className="text-[9px] text-[#9aa19c]">sobró</p></div></div>
    </div>
  );

  return (
    <>
      <div className="mb-7">
        <div className="mb-2 flex items-center gap-2 text-[12px] font-semibold text-[#738078]"><span>Resultados</span><Icon name="chevron" size={12}/><span className="text-[#3b4a41]">Último día cerrado</span></div>
        <h1 className="text-[30px] font-semibold tracking-[-0.035em] text-[#17261e]">Así resultó el día</h1>
        <p data-testid="fecha-resultados" className="mt-1.5 text-sm text-[#68756d]">{fechaLarga(datos.fecha)}{datos.no_abrio ? " · el local no abrió" : datos.produjo_lo_aprobado ? " · se produjo lo aprobado" : datos.produjo_lo_aprobado === false ? " · hubo cambios en lo producido" : ""}{datos.dia_raro ? " · día fuera de lo normal" : ""}</p>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Tile valor={r.quedaron_bien} texto="quedaron bien" clase="bg-[#edf5ec] text-[#326542]" etiqueta="medido"/>
        <Tile valor={r.sobraron} texto="sobraron" clase="bg-[#faf1e8] text-[#9b6038]" etiqueta="medido"/>
        <Tile valor={r.se_agotaron} texto="se agotaron" clase="bg-[#f5eae7] text-[#975247]" etiqueta="estimado"/>
        <Tile valor={r.total_sobro} texto="unidades sobraron en total" clase="bg-white text-[#2c3c33]" etiqueta="medido" decimales={1}/>
      </div>
      {(r.no_se_produjo > 0 || r.revisar_datos > 0 || r.sin_estado > 0) && <p className="mt-3 text-xs text-[#748078]">Además: {plural(r.no_se_produjo, "no se produjo", "no se produjeron")}, {plural(r.revisar_datos, "para revisar datos", "para revisar datos")} y {plural(r.sin_estado, "sin estado", "sin estado")} (sin lo producido) <Etiqueta tipo="medido"/></p>}

      <div className="mt-7 grid gap-5 lg:grid-cols-2">
        <section><p className="text-xs font-bold uppercase tracking-[0.11em] text-[#89928d]">Los que más sobraron</p><div className="mt-3 overflow-hidden rounded-2xl border border-[#dfe4dd] bg-white">{datos.destacados.mas_sobraron.length ? datos.destacados.mas_sobraron.map(fila) : <p className="p-5 text-sm text-[#7d8881]">No sobró nada.</p>}</div></section>
        <section><p className="text-xs font-bold uppercase tracking-[0.11em] text-[#89928d]">Se agotaron</p><div className="mt-3 overflow-hidden rounded-2xl border border-[#dfe4dd] bg-white">{datos.destacados.se_agotaron.length ? datos.destacados.se_agotaron.map(fila) : <p className="p-5 text-sm text-[#7d8881]">Ninguno se agotó.</p>}</div></section>
      </div>

      <div className="mt-5"><Aviso tono="gris" icono="help">{datos.aviso_motor}</Aviso></div>

      <section className="mt-7"><p className="text-xs font-bold uppercase tracking-[0.11em] text-[#89928d]">Todos los productos</p>
        <div className="mt-3 overflow-hidden rounded-2xl border border-[#dfe4dd] bg-white">{datos.productos.map(fila)}</div>
      </section>
    </>
  );
}

function Tile({ valor, texto, clase, etiqueta, decimales = 0 }: { valor: number; texto: string; clase: string; etiqueta: string; decimales?: number }) {
  return <div className={`rounded-2xl border border-[#e3e6df] p-4 ${clase}`}><p className="text-xl font-semibold"><Cifra valor={valor} decimales={decimales} etiqueta={etiqueta}/></p><p className="mt-1 text-[11px] opacity-80">{texto}</p></div>;
}

function Vacio({ texto }: { texto: string }) {
  return <div className="rounded-3xl border border-[#e2e5df] bg-white p-10 text-center"><span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#f1f2ef] text-[#7a857e]"><Icon name="chart" size={22}/></span><p className="mt-4 text-sm text-[#68756d]">{texto}</p></div>;
}
