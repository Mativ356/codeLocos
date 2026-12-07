// «Producción para mañana» (Historia C): la sugerencia de la API, los cambios con su motivo y la
// aprobación. La fecha, la franja «¿me sirve?» y quién aprobó salen de la API, no del diseño.
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, descarga, ErrorApi, type Cifra as TipoCifra, type Opcion, type Opciones, type Panel } from "../api";
import { fechaCorta, fechaLarga, horaChile, numero, plural } from "../formato";
import { Aviso, Boton, Cargando, Cifra, ErrorCaja, Etiqueta, Icon } from "../ui";
import Aprender, { TextoMejora, type Diagnostico } from "./Aprender";
import Cierre from "./Cierre";

type Pestana = "todos" | "revisar" | "por_encargo" | "varios_dias";
export type Fila = {
  id: number; tipo: "un_dia" | "varios_dias"; producto: { id: number; nombre: string }; categoria: string | null;
  lineas_descartadas: number; dias_descartados: number; pestana: Exclude<Pestana, "todos"> | null;
  columnas: Record<string, string | number | null> | null;
  texto?: string; vendido_semana_pasada?: TipoCifra | null;
  etiqueta_sugerida?: string; propuesta?: TipoCifra | null; redondeo?: string | null;
  cantidad?: number | null; motivo?: string | null; aprobada?: TipoCifra | null;
  aprobada_por?: string | null; aprobada_en?: string | null; necesita_numero?: boolean; cambiada?: boolean;
};
type LocalFilas = { local: { id: number; nombre: string }; filas: Fila[] };
type Produccion = {
  id: number; fecha: string; estado: "pendiente" | "aprobada" | "cerrada"; avisos: string[]; vende_en_unidades: boolean;
  locales: LocalFilas[]; pestanas: Record<Pestana, number>; faltan_numeros: number[]; supuestos: string[];
  costos: { escenario: string; texto: string; etiqueta: string };
};

const DUENO = "Lo que haría el dueño (medido)";
const PESTANAS: Array<[Pestana, string]> = [["todos", "Todos"], ["revisar", "Revisar"], ["por_encargo", "Por encargo"], ["varios_dias", "Varios días"]];

// El valor que se ve en la fila: lo aprobado, lo escrito sin aprobar o la propuesta.
const valorDe = (f: Fila) => f.aprobada?.valor ?? f.cantidad ?? f.propuesta?.valor ?? null;

export default function Produccion({ panel, recargarPanel, irAResultados }: { panel: Panel; recargarPanel: () => void; irAResultados: () => void }) {
  const [prod, setProd] = useState<Produccion | null>(null);
  const [diag, setDiag] = useState<Diagnostico | null>(null);
  const [motivos, setMotivos] = useState<Opcion[]>([]);
  const [pestana, setPestana] = useState<Pestana>("todos");
  const [busqueda, setBusqueda] = useState("");
  const [error, setError] = useState<ErrorApi | null>(null);
  const [faltan, setFaltan] = useState<number[]>([]);
  const [detalle, setDetalle] = useState<{ fila: Fila; local: { id: number; nombre: string } } | null>(null);
  const [cerrando, setCerrando] = useState(false);
  const [verDiag, setVerDiag] = useState(false);

  const cargar = useCallback(async () => {
    try {
      setProd(await api.get<Produccion>("/produccion"));
      setDiag(await api.get<Diagnostico>("/diagnostico").catch(() => null));
    } catch (e) {
      setError(e as ErrorApi);
    }
  }, []);

  useEffect(() => {
    if (panel.paso === "aprendiendo" || panel.paso === "fallo") return;
    cargar();
    api.get<Opciones>("/opciones").then((o) => setMotivos(o.motivos_cambio)).catch(() => undefined);
  }, [cargar, panel.paso]);

  // Después de un cierre, Justo vuelve a aprender: se muestra la corrida hasta que esté lista.
  if (panel.paso === "aprendiendo" || panel.paso === "fallo") return <Aprender alTerminar={recargarPanel}/>;
  if (!prod) return error ? <ErrorCaja error={error} reintentar={cargar}/> : <Cargando texto="Cargando la producción…"/>;

  function reemplazar(nueva: Fila) {
    setProd((p) => p && { ...p, locales: p.locales.map((l) => ({ ...l, filas: l.filas.map((f) => (f.id === nueva.id ? { ...f, ...nueva } : f)) })) });
  }

  async function accion(hacer: () => Promise<unknown>) {
    setError(null);
    try {
      await hacer();
      await cargar();
      recargarPanel();
    } catch (e) {
      const err = e as ErrorApi;
      if (err.error === "faltan_numeros") setFaltan((err.datos.filas as number[]) ?? []);
      setError(err);
    }
  }

  const filas = prod.locales.flatMap((l) => l.filas.map((f) => ({ fila: f, local: l.local })));
  const visibles = filas.filter(({ fila }) => (pestana === "todos" || fila.pestana === pestana) && `${fila.producto.nombre} ${fila.categoria ?? ""}`.toLowerCase().includes(busqueda.toLowerCase()));
  const aprobada = prod.estado !== "pendiente";
  const cerrada = prod.estado === "cerrada";
  const quien = filas.find(({ fila }) => fila.aprobada_por)?.fila;
  const atencion = new Set([...filas.filter(({ fila }) => fila.pestana === "revisar" || fila.necesita_numero).map(({ fila }) => fila.id)]).size;
  const cambiadas = filas.filter(({ fila }) => fila.cambiada).length;
  const sinNumero = filas.filter(({ fila }) => fila.necesita_numero).length;
  const puedeCerrar = panel.paso === "cerrar_dia" && panel.fecha === prod.fecha;

  return (
    <>
      <div className="mb-7 flex flex-col items-start justify-between gap-5 sm:flex-row">
        <div>
          <div className="mb-2 flex items-center gap-2 text-[12px] font-semibold text-[#738078]"><span>Producción</span><Icon name="chevron" size={12}/><span className="text-[#3b4a41]">{cerrada ? "Día cerrado" : "Próximo día"}</span></div>
          <h1 className="text-[30px] font-semibold tracking-[-0.035em] text-[#17261e]">Producción para el {fechaLarga(prod.fecha).split(" de ").slice(0, 2).join(" de ")}</h1>
          <p data-testid="fecha-produccion" className="mt-1.5 text-sm text-[#68756d]">{fechaLarga(prod.fecha)} · {prod.locales.map((l) => `Local ${l.local.nombre}`).join(", ")}</p>
        </div>
        <div className="flex w-full gap-2 sm:w-auto">
          <a href={descarga("/produccion/planilla.csv")} className={`flex items-center gap-2 rounded-xl border border-[#d8ddd7] bg-white px-3 py-2.5 text-sm font-semibold text-[#39473f] shadow-sm hover:bg-[#f7f8f5] sm:px-4 ${aprobada ? "" : "pointer-events-none opacity-50"}`}><Icon name="download" size={17}/><span className="hidden min-[390px]:inline">Planilla</span></a>
          <button disabled={aprobada} onClick={() => accion(() => api.post("/produccion/aprobar"))} className="flex items-center gap-2 rounded-xl bg-[#173f2a] px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#0f3520] disabled:bg-[#799182]">
            <Icon name="check" size={17}/>{aprobada ? "Producción aprobada" : "Aprobar producción"}
          </button>
        </div>
      </div>

      {aprobada ? (
        <div className="mb-5 flex flex-col gap-3 rounded-2xl border border-[#bdd7c4] bg-[#e9f4e9] px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3"><div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-[#277345] text-white"><Icon name="check" size={19}/></div>
            <div><p className="text-sm font-semibold text-[#1b5031]">{cerrada ? "Este día ya está cerrado" : `Producción aprobada${quien?.aprobada_por ? ` por ${quien.aprobada_por}` : ""}`}</p><p className="mt-0.5 text-xs text-[#5e7665]">{cerrada ? "Mira cómo resultó en Resultados." : `${horaChile(quien?.aprobada_en)} · Descarga la planilla para tu equipo`}</p></div></div>
          <div className="flex items-center gap-3">
            {cerrada ? <Boton tipo="secundario" onClick={irAResultados}>Ver resultados</Boton> : <>
              <button onClick={() => accion(() => api.post("/produccion/reabrir"))} className="text-xs font-semibold text-[#285d3a] underline underline-offset-4">Reabrir</button>
              <button disabled={!puedeCerrar} onClick={() => setCerrando(true)} className="rounded-xl bg-[#285f3d] px-4 py-2.5 text-xs font-semibold text-white disabled:opacity-50">Cerrar el día</button>
            </>}
          </div>
        </div>
      ) : (
        <div className="mb-5 grid gap-4 xl:grid-cols-[1fr_290px]">
          <div className="flex items-center gap-4 rounded-2xl border border-[#dbe5d8] bg-[#f0f5ed] px-5 py-4">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#dbead8] text-[#285f39]"><Icon name="sparkles" size={20}/></div>
            <div className="flex-1"><p className="text-sm font-semibold text-[#294634]">La sugerencia está lista</p><p className="mt-1 text-xs leading-relaxed text-[#627168]">{diag ? <TextoMejora d={diag}/> : "Considera las ventas hasta el último día cargado."}</p></div>
            {diag?.diagnostico && <button onClick={() => setVerDiag((v) => !v)} className="flex shrink-0 items-center gap-1 text-xs font-semibold text-[#315d3d]">Ver cómo decide <Icon name="arrow" size={14}/></button>}
          </div>
          <div className="flex items-center gap-3 rounded-2xl border border-[#ebe0d2] bg-[#faf4ec] px-4 py-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#f4e4d2] text-[#a45b2d]"><Icon name="warning" size={19}/></div>
            <div><p className="text-sm font-semibold text-[#66452f]">{atencion === 0 ? "Nada pide atención" : `${plural(atencion, "necesita", "necesitan")} atención`}</p><p className="mt-1 text-xs text-[#8b7566]">{sinNumero > 0 ? `${plural(sinNumero, "fila necesita", "filas necesitan")} un número tuyo` : atencion > 0 ? "Revísalos antes de aprobar" : "Puedes aprobar cuando quieras"}</p></div>
          </div>
        </div>
      )}

      {verDiag && diag?.diagnostico && (
        <div className="mb-5 rounded-2xl border border-[#dbe5d8] bg-white p-5 text-xs leading-relaxed text-[#5f6d65]">
          <p className="text-sm font-semibold text-[#294634]">Cómo decide Justo</p>
          <p className="mt-2">Probó modelos con las ventas hasta el {fechaLarga(diag.diagnostico.calibracion[1])} y midió cuánto se equivocaba en las 4 semanas siguientes, sin mirarlas antes. Error del motor: <Cifra valor={diag.diagnostico.wape_agente * 100} unidad="%" etiqueta="medido"/>; repetir la semana pasada: <Cifra valor={diag.diagnostico.wape_dueno * 100} unidad="%" etiqueta="medido"/>.</p>
          <p className="mt-2">Costos: {diag.costos.escenario} ({diag.costos.texto}) <Etiqueta tipo={diag.costos.etiqueta}/></p>
          {diag.supuestos.length > 0 && <ul className="mt-2 space-y-1">{diag.supuestos.map((s) => <li key={s}>• {s}</li>)}</ul>}
        </div>
      )}

      <section className="overflow-hidden rounded-2xl border border-[#dfe3dc] bg-white shadow-[0_1px_2px_rgba(20,40,28,0.03)]">
        <div className="flex flex-col gap-3 border-b border-[#e8eae5] px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <div className="flex max-w-full gap-1 overflow-x-auto rounded-xl bg-[#f3f4f0] p-1">
            {PESTANAS.map(([clave, etiqueta]) => (
              <button key={clave} onClick={() => setPestana(clave)} className={`whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold transition ${pestana === clave ? "bg-white text-[#23342a] shadow-sm" : "text-[#77827b] hover:text-[#3c4c42]"}`}>{etiqueta}<span className={`ml-1.5 ${pestana === clave ? "text-[#6d7971]" : "text-[#9aa19c]"}`}>{prod.pestanas[clave]}</span></button>
            ))}
          </div>
          <label className="flex w-full items-center gap-2 rounded-xl border border-[#dde1dc] bg-white px-3 py-2 text-[#8b948e] focus-within:border-[#789681] sm:w-[260px]">
            <Icon name="search" size={16}/><input value={busqueda} onChange={(e) => setBusqueda(e.target.value)} placeholder="Buscar producto" className="w-full bg-transparent text-xs text-[#28362e] outline-none placeholder:text-[#9ba29e]"/>
          </label>
        </div>

        <div className="overflow-x-auto">
          <div className="grid min-w-[960px] grid-cols-[minmax(200px,1.2fr)_250px_130px_minmax(260px,1.5fr)_38px] border-b border-[#e8eae5] bg-[#fafbf8] px-5 py-3 text-[10px] font-bold uppercase tracking-[0.11em] text-[#8d9690]">
            <div>Producto</div><div className="text-center">Sugerencia</div><div className="text-center">Semana pasada</div><div>Por qué</div><div></div>
          </div>
          {visibles.map(({ fila, local }) => (
            <FilaProduccion key={fila.id} fila={fila} motivos={motivos} bloqueada={aprobada} falta={faltan.includes(fila.id)} unidades={prod.vende_en_unidades}
              alCambiar={reemplazar} alAprobar={() => cargar().then(recargarPanel)} verDetalle={() => setDetalle({ fila, local })}/>
          ))}
          {visibles.length === 0 && <div className="py-14 text-center text-sm text-[#7d8881]">No encontramos productos con ese filtro.</div>}
        </div>

        <div className="flex flex-col gap-1 border-t border-[#e5e8e2] bg-[#fafbf8] px-5 py-3.5 sm:flex-row sm:items-center sm:justify-between">
          <p className="flex items-center gap-2 text-[11px] text-[#7d8781]"><Icon name="lock" size={13}/> Nada se produce hasta que tú lo apruebes.</p>
          <p className="text-[11px] font-medium text-[#657269]">{cambiadas > 0 ? `${plural(cambiadas, "cantidad cambiada", "cantidades cambiadas")}` : "Sin cambios manuales"}</p>
        </div>
      </section>

      <ErrorCaja error={error}/>
      {(prod.avisos.length > 0 || prod.supuestos.length > 0) && (
        <div className="mt-5 space-y-2">
          {prod.avisos.map((a) => <Aviso key={a} tono="ambar" icono="warning">{a}</Aviso>)}
          {prod.supuestos.map((s) => <Aviso key={s} tono="gris" icono="help">{s} <Etiqueta tipo="supuesto"/></Aviso>)}
        </div>
      )}

      {detalle && <Detalle fila={detalle.fila} local={detalle.local} costos={prod.costos} cerrar={() => setDetalle(null)}/>}
      {cerrando && <Cierre fecha={prod.fecha} cerrar={() => setCerrando(false)} alGuardar={() => { setCerrando(false); recargarPanel(); irAResultados(); }}/>}
    </>
  );
}

function FilaProduccion({ fila, motivos, bloqueada, falta, unidades, alCambiar, alAprobar, verDetalle }: {
  fila: Fila; motivos: Opcion[]; bloqueada: boolean; falta: boolean; unidades: boolean;
  alCambiar: (f: Fila) => void; alAprobar: () => void; verDetalle: () => void;
}) {
  const actual = valorDe(fila);
  const enTexto = (v: number | null) => (v === null ? "" : String(v).replace(".", ","));
  const [texto, setTexto] = useState(enTexto(actual));
  const [motivo, setMotivo] = useState(fila.motivo ?? "");
  const [error, setError] = useState<ErrorApi | null>(null);
  useEffect(() => { setTexto(enTexto(actual)); setMotivo(fila.motivo ?? ""); }, [actual, fila.motivo]);

  const escrito = texto.trim() === "" ? null : Number(texto.replace(",", "."));
  const distinto = escrito !== actual;
  const pideMotivo = fila.propuesta != null && escrito !== null && escrito !== fila.propuesta.valor;
  const paso = unidades ? 1 : 0.1;
  const aprobadaFila = fila.aprobada != null;

  async function guardar() {
    setError(null);
    try {
      alCambiar(await api.patch<Fila>(`/produccion/filas/${fila.id}`, { cantidad: escrito, motivo: pideMotivo ? motivo : "" }));
    } catch (e) {
      setError(e as ErrorApi);
    }
  }
  async function aprobar() {
    setError(null);
    try {
      await api.post(`/produccion/filas/${fila.id}/aprobar`, distinto ? { cantidad: escrito, motivo: pideMotivo ? motivo : "" } : {});
      alAprobar();
    } catch (e) {
      setError(e as ErrorApi);
    }
  }

  const sumar = (d: number) => setTexto(enTexto(Math.max(0, Number(((escrito ?? 0) + d).toFixed(1)))));
  const columnas = fila.columnas ?? {};
  const problema = columnas["Problema de datos"];
  const atencion = fila.pestana === "revisar" || fila.necesita_numero;

  return (
    <div data-testid="fila" data-producto={fila.producto.nombre} className={`grid min-h-[78px] min-w-[960px] grid-cols-[minmax(200px,1.2fr)_250px_130px_minmax(260px,1.5fr)_38px] items-center border-b border-[#edf0eb] px-5 py-3 last:border-0 hover:bg-[#fbfcf9] ${falta ? "bg-[#fdf6f0]" : ""}`}>
      <div className="pr-4">
        <div className="flex items-center gap-2">
          <button onClick={verDetalle} className="text-left text-sm font-semibold text-[#23342a] hover:text-[#1e6840]">{fila.producto.nombre}</button>
          {atencion && <span className="h-1.5 w-1.5 rounded-full bg-[#e17848]"/>}
          {aprobadaFila && <Icon name="check" size={14} className="text-[#3f794f]"/>}
        </div>
        <p className="mt-1 text-[11px] text-[#89928c]">{fila.categoria ? `Categoría ${fila.categoria}` : "Sin categoría"}</p>
      </div>
      <div className="flex flex-col items-center gap-1.5">
        {fila.tipo === "varios_dias" ? (
          <span className="rounded-full bg-[#ece8f4] px-2.5 py-1 text-[10px] font-bold text-[#695b8b]">DURA VARIOS DÍAS</span>
        ) : (
          <>
            <div className="flex items-center gap-2">
              <div className={`flex items-center rounded-lg border bg-white ${fila.cambiada || distinto ? "border-[#d9a36b] ring-2 ring-[#f6eadc]" : fila.necesita_numero ? "border-[#e0a58a]" : "border-[#dce1da]"}`}>
                <button disabled={bloqueada || aprobadaFila} onClick={() => sumar(-paso)} className="px-2 py-1 text-[#8b948e] disabled:opacity-40">−</button>
                <input aria-label={`Cantidad de ${fila.producto.nombre}`} disabled={bloqueada || aprobadaFila} value={texto} placeholder={fila.necesita_numero ? "?" : ""} onChange={(e) => setTexto(e.target.value)} inputMode="decimal" className="w-14 border-x border-[#e6e9e4] py-1 text-center text-sm font-bold outline-none disabled:bg-white"/>
                <button disabled={bloqueada || aprobadaFila} onClick={() => sumar(paso)} className="px-2 py-1 text-[#607067] disabled:opacity-40">+</button>
              </div>
              {!bloqueada && !aprobadaFila && <button title="Aprobar este producto" aria-label={`Aprobar ${fila.producto.nombre}`} onClick={aprobar} className="rounded-lg border border-[#cfe0ce] p-1.5 text-[#376244] hover:bg-[#f1f7ef]"><Icon name="check" size={14}/></button>}
            </div>
            {fila.propuesta ? <span className="text-[10px] text-[#8d9690]">Sugerida <Cifra valor={fila.propuesta.valor} etiqueta={fila.propuesta.etiqueta}/>{fila.redondeo ? ` · ${fila.redondeo}` : ""}</span>
              : fila.necesita_numero ? <span className="text-[10px] font-semibold text-[#a45b2d]">Sin sugerencia: escribe un número</span>
              : <span className="text-[10px] text-[#8d9690]">Sin sugerencia · el número es tuyo</span>}
            {distinto && !bloqueada && (
              <div className="flex items-center gap-1">
                {pideMotivo && <select aria-label={`Motivo de ${fila.producto.nombre}`} value={motivo} onChange={(e) => setMotivo(e.target.value)} className="rounded-lg border border-[#dce1da] px-1.5 py-1 text-[10px]"><option value="">Motivo…</option>{motivos.map((m) => <option key={m.codigo} value={m.codigo}>{m.nombre}</option>)}</select>}
                <button disabled={pideMotivo && !motivo} onClick={guardar} className="rounded-lg bg-[#285f3d] px-2 py-1 text-[10px] font-semibold text-white disabled:opacity-50">Guardar</button>
              </div>
            )}
            {fila.cambiada && !distinto && fila.motivo && <span className="text-[10px] text-[#986039]">Cambiada · {motivos.find((m) => m.codigo === fila.motivo)?.nombre ?? fila.motivo}</span>}
            {error && <span role="alert" className="max-w-[230px] text-center text-[10px] text-[#a85145]">{error.message}</span>}
          </>
        )}
      </div>
      <div className="text-center text-sm text-[#59665e]">
        {fila.tipo === "varios_dias" ? <Cifra valor={fila.vendido_semana_pasada?.valor} etiqueta={fila.vendido_semana_pasada?.etiqueta}/> : <Cifra valor={columnas[DUENO] as number | null} etiqueta="medido"/>}
      </div>
      <div className="flex items-start gap-2 pr-4 text-xs leading-relaxed text-[#606d65]">
        {(problema || fila.lineas_descartadas > 0) && <Icon name="warning" size={15} className="mt-0.5 shrink-0 text-[#d57242]"/>}
        <div>
          {fila.tipo === "varios_dias" ? fila.texto : columnas["Explicación"]}
          {columnas["Por encargo"] && <span className="ml-1 rounded-full bg-[#f5ede4] px-2 py-0.5 text-[9px] font-bold text-[#9a5a34]">POR ENCARGO</span>}
          {problema && <p className="mt-1 text-[#a45b2d]">{problema}</p>}
          {fila.lineas_descartadas > 0 && <p className="mt-1 text-[#a45b2d]">{plural(fila.lineas_descartadas, "línea descartada", "líneas descartadas")} en la historia <Etiqueta tipo="medido"/></p>}
        </div>
      </div>
      <button onClick={verDetalle} aria-label={`Detalle de ${fila.producto.nombre}`} className="rounded-lg p-2 text-[#89928c] hover:bg-[#eef1ec] hover:text-[#33443a]"><Icon name="chevron" size={16}/></button>
    </div>
  );
}

type Serie = { producto: string; local: string; fechas: string[]; venta: Array<number | null>; agente?: Array<number | null>; dueno?: Array<number | null>; etiquetas: Record<string, string>; costos: { escenario: string; texto: string; etiqueta: string }; con_pronosticos: boolean; supuestos?: string[] };

function Detalle({ fila, local, costos, cerrar }: { fila: Fila; local: { id: number; nombre: string }; costos: Produccion["costos"]; cerrar: () => void }) {
  const [serie, setSerie] = useState<Serie | null>(null);
  const [error, setError] = useState<ErrorApi | null>(null);
  useEffect(() => {
    api.get<Serie>(`/productos/${fila.producto.id}/serie?local=${local.id}`).then(setSerie).catch(setError);
  }, [fila.producto.id, local.id]);
  const columnas = fila.columnas ?? {};

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-[#102018]/25 backdrop-blur-[2px]" onMouseDown={cerrar}>
      <aside role="dialog" aria-label={`Detalle de ${fila.producto.nombre}`} className="h-full w-full max-w-[480px] overflow-y-auto bg-[#fbfcf9] p-5 shadow-[-16px_0_50px_rgba(27,45,34,0.14)] sm:p-7" onMouseDown={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between"><span className="rounded-full bg-[#e8f0e6] px-2.5 py-1 text-[10px] font-bold uppercase tracking-wide text-[#426349]">{fila.categoria ? `Categoría ${fila.categoria}` : "Sin categoría"} · Local {local.nombre}</span><button onClick={cerrar} aria-label="Cerrar" className="rounded-lg p-2 text-[#78847c] hover:bg-[#eef0eb]"><Icon name="close"/></button></div>
        <h2 className="mt-5 text-2xl font-semibold tracking-tight">{fila.producto.nombre}</h2>
        <p className="mt-1 text-sm text-[#748078]">Detalle de la sugerencia</p>
        <div className="mt-7 grid grid-cols-2 gap-3">
          <div className="rounded-2xl border border-[#dfe5dd] bg-white p-4"><p className="text-[10px] font-bold uppercase tracking-wider text-[#8c958f]">Sugerencia</p><p className="mt-2 text-2xl font-semibold"><Cifra valor={fila.propuesta?.valor} etiqueta={fila.propuesta?.etiqueta}/></p></div>
          <div className="rounded-2xl border border-[#dfe5dd] bg-white p-4"><p className="text-[10px] font-bold uppercase tracking-wider text-[#8c958f]">Semana pasada</p><p className="mt-2 text-2xl font-semibold">{fila.tipo === "varios_dias" ? <Cifra valor={fila.vendido_semana_pasada?.valor} etiqueta="medido"/> : <Cifra valor={columnas[DUENO] as number | null} etiqueta="medido"/>}</p></div>
        </div>
        <div className="mt-6 rounded-2xl bg-[#eef4ec] p-5"><div className="flex items-center gap-2 text-sm font-semibold text-[#31573d]"><Icon name="sparkles" size={17}/> Por qué sugerimos esto</div><p className="mt-2 text-sm leading-relaxed text-[#5f7165]">{fila.tipo === "varios_dias" ? fila.texto : columnas["Explicación"] ?? "—"}</p>{columnas["Origen de la sugerencia"] && <p className="mt-2 text-[11px] text-[#7b867f]">Origen: {columnas["Origen de la sugerencia"]}</p>}</div>
        <h3 className="mt-8 text-sm font-semibold">Ventas por día{serie ? ` · ${serie.fechas.length} días` : ""}</h3>
        {error ? <ErrorCaja error={error}/> : !serie ? <Cargando/> : <Grafico serie={serie}/>}
        <div className="mt-6 border-t border-[#e2e6e0] pt-5 text-xs"><div className="flex justify-between gap-3"><span className="text-[#7a857e]">Escenario de costos</span><span className="text-right font-semibold">{costos.escenario} <em className="font-normal text-[#9a765e]">· {costos.texto}</em> <Etiqueta tipo={costos.etiqueta}/></span></div></div>
      </aside>
    </div>
  );
}

// Barras = venta (medido); líneas = lo que habría sugerido el motor y repetir la semana pasada.
function Grafico({ serie }: { serie: Serie }) {
  const [sobre, setSobre] = useState<number | null>(null);
  const alto = 150, ancho = 400;
  const max = useMemo(() => Math.max(1, ...[...serie.venta, ...(serie.agente ?? []), ...(serie.dueno ?? [])].filter((v): v is number => v != null)), [serie]);
  const n = serie.fechas.length;
  const paso = ancho / Math.max(1, n);
  const y = (v: number) => alto - (v / max) * (alto - 8);
  const linea = (datos?: Array<number | null>) => datos?.map((v, i) => (v == null ? "" : `${i === 0 || datos[i - 1] == null ? "M" : "L"}${(i + 0.5) * paso},${y(v)}`)).join(" ");
  const i = sobre;
  return (
    <div className="mt-4">
      <div className="mb-3 flex flex-wrap gap-3 text-[10px] text-[#6f7b73]">
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm bg-[#c9dac8]"/>Venta <Etiqueta tipo={serie.etiquetas.venta}/></span>
        {serie.con_pronosticos && <><span className="flex items-center gap-1.5"><span className="h-0.5 w-4 bg-[#2f7046]"/>Motor <Etiqueta tipo={serie.etiquetas.agente}/></span><span className="flex items-center gap-1.5"><span className="h-0.5 w-4 border-t-2 border-dashed border-[#a96a3d]"/>Semana pasada <Etiqueta tipo={serie.etiquetas.dueno}/></span></>}
      </div>
      <svg viewBox={`0 0 ${ancho} ${alto}`} className="w-full" onMouseLeave={() => setSobre(null)}>
        <line x1="0" x2={ancho} y1={alto} y2={alto} stroke="#dfe4de"/>
        {serie.venta.map((v, k) => v == null ? null : <rect key={k} x={k * paso + 1} y={y(v)} width={Math.max(1, paso - 2)} height={alto - y(v)} rx="2" fill={k === i ? "#8fb38f" : "#c9dac8"}/>)}
        {serie.con_pronosticos && <path d={linea(serie.dueno)} fill="none" stroke="#a96a3d" strokeWidth="2" strokeDasharray="4 3"/>}
        {serie.con_pronosticos && <path d={linea(serie.agente)} fill="none" stroke="#2f7046" strokeWidth="2"/>}
        {serie.fechas.map((_, k) => <rect key={k} x={k * paso} y="0" width={paso} height={alto} fill="transparent" onMouseEnter={() => setSobre(k)}/>)}
      </svg>
      <div className="mt-1 flex justify-between text-[9px] text-[#9aa29d]"><span>{fechaCorta(serie.fechas[0])}</span><span>{fechaCorta(serie.fechas[n - 1])}</span></div>
      <p className="mt-2 h-4 text-[11px] text-[#5f6d65]">{i != null ? `${fechaCorta(serie.fechas[i])} · venta ${numero(serie.venta[i])}${serie.con_pronosticos ? ` · motor ${numero(serie.agente?.[i])} · semana pasada ${numero(serie.dueno?.[i])}` : ""}` : "Pasa el mouse sobre el gráfico para ver cada día."}</p>
      {serie.supuestos?.map((s) => <p key={s} className="mt-1 text-[10px] text-[#8a938e]">{s} <Etiqueta tipo="supuesto"/></p>)}
    </div>
  );
}
