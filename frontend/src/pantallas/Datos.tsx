// «Datos de venta» (Historia E): los archivos subidos, la historia para descargar y borrar todo.
import { useEffect, useState, type FormEvent } from "react";
import { api, descarga, ErrorApi } from "../api";
import { fechaCorta, horaChile } from "../formato";
import { Boton, Campo, Cargando, Cifra, ENTRADA, ErrorCaja, Icon } from "../ui";

type Archivo = { id: number; tipo: "historia" | "cierre"; subido: string; estado: string; veredicto: string | null; resumen: null | { desde: string; hasta: string; dias: number; productos: number; lineas: number } };

const VEREDICTO: Record<string, string> = { aprobado: "Aprobado", aprobado_con_observaciones: "Con observaciones", rechazado: "Rechazado" };

export default function Datos({ alBorrar }: { alBorrar: () => void }) {
  const [archivos, setArchivos] = useState<Archivo[] | null>(null);
  const [error, setError] = useState<ErrorApi | null>(null);
  const [borrando, setBorrando] = useState(false);
  const [contrasena, setContrasena] = useState("");
  const [errorBorrar, setErrorBorrar] = useState<ErrorApi | null>(null);

  useEffect(() => {
    api.get<{ archivos: Archivo[] }>("/ventas/archivos").then((r) => setArchivos(r.archivos)).catch(setError);
  }, []);

  async function borrar(e: FormEvent) {
    e.preventDefault();
    setErrorBorrar(null);
    try {
      await api.post("/cuenta/borrar", { contrasena });
      alBorrar();
    } catch (err) {
      setErrorBorrar(err as ErrorApi);
    }
  }

  return (
    <>
      <div className="mb-7 flex flex-col items-start justify-between gap-5 sm:flex-row">
        <div>
          <h1 className="text-[30px] font-semibold tracking-[-0.035em] text-[#17261e]">Datos de venta</h1>
          <p className="mt-1.5 text-sm text-[#68756d]">Lo que Justo guardó de tus archivos. Los originales se borran después de revisarlos.</p>
        </div>
        <a href={descarga("/ventas/historia.csv")} className="flex items-center gap-2 rounded-xl border border-[#d8ddd7] bg-white px-4 py-2.5 text-sm font-semibold text-[#39473f] shadow-sm hover:bg-[#f7f8f5]"><Icon name="download" size={17}/>Descargar historia</a>
      </div>

      <section className="overflow-hidden rounded-2xl border border-[#dfe3dc] bg-white">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead className="bg-[#fafbf8] text-[10px] font-bold uppercase tracking-[0.11em] text-[#8d9690]"><tr><th className="px-5 py-3">Subido</th><th className="px-3 py-3">Tipo</th><th className="px-3 py-3">Veredicto</th><th className="px-3 py-3">Periodo</th><th className="px-3 py-3 text-right">Días</th><th className="px-5 py-3 text-right">Líneas</th></tr></thead>
            <tbody>{(archivos ?? []).map((a) => (
              <tr key={a.id} className="border-t border-[#edf0eb] text-[#4e5b53]">
                <td className="px-5 py-3">{horaChile(a.subido)}</td>
                <td className="px-3 py-3">{a.tipo === "historia" ? "Historia" : "Cierre del día"}{a.estado === "reemplazado" ? " · reemplazado" : ""}</td>
                <td className="px-3 py-3">{a.veredicto ? VEREDICTO[a.veredicto] ?? a.veredicto : a.estado === "subido" ? "Sin revisar" : "—"}</td>
                <td className="px-3 py-3">{a.resumen?.desde ? `${fechaCorta(a.resumen.desde)} a ${fechaCorta(a.resumen.hasta)}` : "—"}</td>
                <td className="px-3 py-3 text-right">{a.resumen?.dias != null ? <Cifra valor={a.resumen.dias} decimales={0} etiqueta="medido"/> : "—"}</td>
                <td className="px-5 py-3 text-right">{a.resumen ? <Cifra valor={a.resumen.lineas} decimales={0} etiqueta="medido"/> : "—"}</td>
              </tr>))}</tbody>
          </table>
          {!archivos && !error && <Cargando/>}
          {archivos?.length === 0 && <p className="p-8 text-center text-sm text-[#7d8881]">Todavía no hay archivos.</p>}
        </div>
      </section>
      <ErrorCaja error={error}/>

      <section className="mt-8 rounded-2xl border border-[#ead9d5] bg-white p-5">
        <p className="text-sm font-semibold text-[#65443f]">Borrar mi cuenta y mis datos</p>
        <p className="mt-1 text-xs leading-relaxed text-[#806c68]">Se borran tu cuenta, tu empresa, las ventas, las producciones y los cierres. No se puede deshacer.</p>
        {!borrando ? <Boton className="mt-4" tipo="secundario" onClick={() => setBorrando(true)}>Quiero borrar todo</Boton> : (
          <form onSubmit={borrar} className="mt-4 max-w-[360px] space-y-3">
            <Campo etiqueta="Escribe tu contraseña para confirmar"><input type="password" required value={contrasena} onChange={(e) => setContrasena(e.target.value)} className={ENTRADA}/></Campo>
            <ErrorCaja error={errorBorrar}/>
            <div className="flex gap-2"><Boton tipo="texto" onClick={() => setBorrando(false)}>Cancelar</Boton><button type="submit" className="rounded-xl bg-[#a74e43] px-4 py-3 text-sm font-semibold text-white">Borrar todo</button></div>
          </form>
        )}
      </section>
    </>
  );
}
