// «¿Cuánto dura cada producto?» (Historia B). Lo que propuso la IA o la regla, y la persona corrige
// solo las excepciones. Sin los productos de ejemplo del diseño.
import { useEffect, useMemo, useState } from "react";
import { api, ErrorApi, type Cifra as TipoCifra } from "../api";
import { plural } from "../formato";
import { Aviso, Boton, Cargando, Cifra, ErrorCaja, Icon } from "../ui";

type Producto = {
  id: number; nombre: string; categoria: string | null; venta_media: TipoCifra;
  duracion: "un_dia" | "varios_dias"; duracion_propuesta: boolean; duracion_origen: "ia" | "regla" | "persona" | null;
  se_vende: boolean; nuevo: boolean;
};
type Respuesta = { productos: Producto[]; conteo: { todos: number; varios_dias: number; no_se_venden: number; propuestas: number }; confirmados: boolean };

const ORIGEN: Record<string, string> = { ia: "Propuesta por IA", regla: "1 día por regla", persona: "Cambiada por ti" };

export default function Productos({ alConfirmar }: { alConfirmar: () => void }) {
  const [datos, setDatos] = useState<Respuesta | null>(null);
  const [filtro, setFiltro] = useState<"todos" | "varios" | "no">("todos");
  const [busqueda, setBusqueda] = useState("");
  const [categoria, setCategoria] = useState("");
  const [error, setError] = useState<ErrorApi | null>(null);
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    api.get<Respuesta>("/productos").then(setDatos).catch(setError);
  }, []);

  async function cambiar(cuerpo: Record<string, unknown>) {
    setError(null);
    try {
      setDatos(await api.patch<Respuesta>("/productos", cuerpo));
    } catch (e) {
      setError(e as ErrorApi);
    }
  }

  async function confirmar() {
    setEnviando(true);
    setError(null);
    try {
      await api.post("/productos/confirmar");
      alConfirmar();
    } catch (e) {
      setError(e as ErrorApi);
    } finally {
      setEnviando(false);
    }
  }

  const categorias = useMemo(() => [...new Set((datos?.productos ?? []).map((p) => p.categoria).filter((c): c is string => !!c))].sort(), [datos]);
  const visibles = (datos?.productos ?? []).filter((p) =>
    (filtro === "todos" || (filtro === "varios" ? p.duracion === "varios_dias" : !p.se_vende)) &&
    `${p.nombre} ${p.categoria ?? ""}`.toLowerCase().includes(busqueda.toLowerCase()));

  if (!datos) return <main className="mx-auto max-w-[980px] px-4 py-9 sm:px-7">{error ? <ErrorCaja error={error}/> : <Cargando texto="Cargando tus productos…"/>}</main>;
  const { conteo } = datos;
  const unDia = datos.productos.filter((p) => p.se_vende && p.duracion === "un_dia").length;

  return (
    <main className="mx-auto max-w-[980px] px-4 py-9 sm:px-7">
      <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#64806c]">Último paso antes de aprender</p>
      <h1 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">¿Cuánto dura cada producto?</h1>
      <p className="mt-2 max-w-[700px] text-sm leading-relaxed text-[#748078]">Propusimos una duración para cada producto. Confirma las propuestas o corrige solo las excepciones.</p>
      <div className="mt-6 flex flex-col gap-3 rounded-2xl border border-[#dfe4dd] bg-white p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex gap-1 rounded-xl bg-[#f2f4f0] p-1">
          {([["todos", "Todos", conteo.todos], ["varios", "Varios días", conteo.varios_dias], ["no", "No se venden", conteo.no_se_venden]] as const).map(([clave, etiqueta, n]) => (
            <button key={clave} onClick={() => setFiltro(clave)} className={`rounded-lg px-3 py-2 text-xs font-semibold ${filtro === clave ? "bg-white shadow-sm" : "text-[#7d8781]"}`}>{etiqueta} <span className="ml-1 text-[#919994]">{n}</span></button>
          ))}
        </div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <label className="flex flex-1 items-center gap-2 rounded-xl border border-[#dce1db] px-3 py-2 text-[#8a948e] sm:w-56"><Icon name="search" size={15}/><input value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Buscar producto" className="w-full text-xs outline-none"/></label>
          {categorias.length > 0 && (
            <div className="flex items-center gap-1 rounded-xl border border-[#dce1db] px-2 py-1">
              <select aria-label="Categoría" value={categoria} onChange={(e) => setCategoria(e.target.value)} className="bg-transparent py-1 text-xs font-semibold outline-none"><option value="">Cambiar una categoría…</option>{categorias.map((c) => <option key={c} value={c}>Categoría {c}</option>)}</select>
              {categoria && <><button onClick={() => cambiar({ categoria, duracion: "un_dia" })} className="rounded-lg px-2 py-1 text-[11px] font-semibold text-[#376244] hover:bg-[#f1f7ef]">a 1 día</button><button onClick={() => cambiar({ categoria, duracion: "varios_dias" })} className="rounded-lg px-2 py-1 text-[11px] font-semibold text-[#805b3f] hover:bg-[#faf4ec]">a varios días</button></>}
            </div>
          )}
        </div>
      </div>
      <div className="mt-3 overflow-hidden rounded-2xl border border-[#dfe3dd] bg-white">
        <div className="overflow-x-auto">
          <div className="grid min-w-[760px] grid-cols-[1.4fr_150px_220px_100px] bg-[#f7f8f5] px-5 py-3 text-[10px] font-bold uppercase tracking-wider text-[#8d9690]"><span>Producto</span><span>Venta diaria</span><span>Duración</span><span className="text-center">No lo vendo</span></div>
          {visibles.map((p) => (
            <div key={p.id} data-testid="producto" className="grid min-w-[760px] grid-cols-[1.4fr_150px_220px_100px] items-center border-t border-[#edf0eb] px-5 py-3.5">
              <div><p className="text-sm font-semibold">{p.nombre}{p.nuevo && <span className="ml-2 rounded-full bg-[#eef0f7] px-2 py-0.5 text-[9px] font-bold uppercase text-[#4f5f8f]">nuevo</span>}</p><p className="mt-0.5 text-[11px] text-[#909893]">{p.categoria ? `Categoría ${p.categoria}` : "Sin categoría"}</p></div>
              <span className="text-xs text-[#627068]"><Cifra valor={p.venta_media.valor} etiqueta={p.venta_media.etiqueta}/></span>
              <div>
                <select aria-label={`Duración de ${p.nombre}`} disabled={!p.duracion_propuesta} value={p.duracion} onChange={(e) => cambiar({ ids: [p.id], duracion: e.target.value })} className={`w-[150px] rounded-lg border px-2.5 py-2 text-xs font-semibold outline-none disabled:opacity-60 ${p.duracion === "varios_dias" ? "border-[#d9c9b8] bg-[#faf4ec] text-[#805b3f]" : "border-[#cfe0ce] bg-[#f1f7ef] text-[#376244]"}`}><option value="un_dia">1 día</option><option value="varios_dias">Varios días</option></select>
                <p className="mt-1 text-[10px] text-[#9aa19c]">{p.duracion_propuesta ? ORIGEN[p.duracion_origen ?? "regla"] : "Confirmado"}</p>
              </div>
              <label className="flex justify-center"><input type="checkbox" aria-label={`No vendo ${p.nombre}`} disabled={!p.duracion_propuesta} checked={!p.se_vende} onChange={(e) => cambiar({ ids: [p.id], se_vende: !e.target.checked })} className="h-4 w-4 accent-[#285f3d]"/></label>
            </div>
          ))}
          {visibles.length === 0 && <div className="py-14 text-center text-sm text-[#7d8881]">No hay productos con ese filtro.</div>}
        </div>
      </div>
      <div className="mt-4"><Aviso tono="ambar" icono="warning"><strong className="font-semibold">Los productos que duran varios días se seguirán registrando.</strong> Aparecerán en la producción sin cantidad sugerida: para sugerirlos, Justo tendría que saber cuánto queda de días anteriores.</Aviso></div>
      <ErrorCaja error={error}/>
      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-[11px] text-[#7c8780]">{plural(unDia, "producto de un día", "productos de un día")} · {plural(conteo.varios_dias, "dura varios días", "duran varios días")} · {plural(conteo.no_se_venden, "no se vende", "no se venden")}</p>
        <Boton disabled={enviando} onClick={confirmar}>Confirmar productos <Icon name="arrow" size={16}/></Boton>
      </div>
    </main>
  );
}
