// La app: qué pantalla mostrar sale de la API (spec 006, D3), no de un estado inventado.
import { useCallback, useEffect, useState } from "react";
import { api, ErrorApi, type Empresa as TipoEmpresa, type Panel } from "./api";
import { Brand, Cargando, ErrorCaja, Icon, type IconName } from "./ui";
import Cuenta from "./pantallas/Cuenta";
import Empresa from "./pantallas/Empresa";
import PrimeraVez from "./pantallas/PrimeraVez";
import Produccion from "./pantallas/Produccion";
import Resultados from "./pantallas/Resultados";
import Datos from "./pantallas/Datos";
import Inicio from "./pantallas/Inicio";

export type Usuario = { nombre: string; correo: string };
type Vista = "inicio" | "produccion" | "resultados" | "datos";

type Estado =
  | { tipo: "cargando" }
  | { tipo: "error"; error: unknown }
  | { tipo: "sin_sesion" }
  | { tipo: "sin_empresa"; usuario: Usuario }
  | { tipo: "lista"; usuario: Usuario; empresa: TipoEmpresa; panel: Panel };

export function iniciales(nombre: string): string {
  return nombre.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("") || "·";
}

function App() {
  const [estado, setEstado] = useState<Estado>({ tipo: "cargando" });
  const [vista, setVista] = useState<Vista>("produccion");

  const cargar = useCallback(async () => {
    try {
      const usuario = await api.get<Usuario>("/cuenta");
      try {
        const [empresa, panel] = await Promise.all([api.get<TipoEmpresa>("/empresa"), api.get<Panel>("/panel")]);
        setEstado({ tipo: "lista", usuario, empresa, panel });
      } catch (error) {
        if (error instanceof ErrorApi && error.error === "sin_empresa") setEstado({ tipo: "sin_empresa", usuario });
        else throw error;
      }
    } catch (error) {
      if (error instanceof ErrorApi && (error.status === 403 || error.error === "sin_sesion")) setEstado({ tipo: "sin_sesion" });
      else setEstado({ tipo: "error", error });
    }
  }, []);

  useEffect(() => {
    cargar();
  }, [cargar]);

  async function salir() {
    try {
      await api.delete("/cuenta/sesion");
    } finally {
      setEstado({ tipo: "sin_sesion" });
    }
  }

  if (estado.tipo === "cargando") return <div className="min-h-screen bg-[#f5f6f2]"><Cargando/></div>;
  if (estado.tipo === "error") return <div className="mx-auto max-w-[520px] p-8"><Brand/><ErrorCaja error={estado.error} reintentar={cargar}/></div>;
  if (estado.tipo === "sin_sesion") return <Cuenta alEntrar={cargar}/>;
  if (estado.tipo === "sin_empresa") return <Empresa usuario={estado.usuario} alTerminar={cargar}/>;

  const { usuario, empresa, panel } = estado;
  // Hasta que hay producción, la empresa recorre la primera vez: subir, columnas, productos, aprender.
  if (!panel.disponible.produccion) return <PrimeraVez usuario={usuario} empresa={empresa} panel={panel} recargar={cargar} salir={salir}/>;

  const menu: Array<[Vista, string, IconName, boolean]> = [
    ["inicio", "Inicio", "home", true],
    ["produccion", "Producción", "calendar", panel.disponible.produccion],
    ["resultados", "Resultados", "chart", panel.disponible.resultados],
    ["datos", "Datos de venta", "database", panel.disponible.datos],
  ];
  const pendiente = panel.paso === "aprobar";

  return (
    <div className="min-h-screen bg-[#f5f6f2] text-[#1d2a23]">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-[236px] flex-col border-r border-[#e4e7df] bg-[#fbfcf8] px-4 py-5 lg:flex">
        <div className="px-2"><Brand/></div>
        <nav className="mt-9 space-y-1">
          {menu.map(([clave, etiqueta, icono, habilitada]) => (
            <button key={clave} disabled={!habilitada} onClick={() => setVista(clave)} className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition disabled:opacity-40 ${vista === clave ? "bg-[#e5efe6] text-[#173f2a]" : "text-[#637068] hover:bg-[#f0f2ed] hover:text-[#26362d]"}`}>
              <Icon name={icono} size={19}/>{etiqueta}
              {clave === "produccion" && pendiente && <span className="ml-auto h-2 w-2 rounded-full bg-[#de6c43]"/>}
            </button>
          ))}
        </nav>
        <div className="mt-auto">
          <div className="flex w-full items-center gap-3 rounded-xl px-2 py-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#d8a777] text-xs font-bold text-white">{iniciales(usuario.nombre)}</div>
            <div className="min-w-0 flex-1"><p className="truncate text-xs font-semibold">{usuario.nombre}</p><p className="truncate text-[11px] text-[#89928d]">{usuario.correo}</p></div>
          </div>
          <button onClick={salir} className="mt-1 w-full rounded-xl px-3 py-2 text-left text-xs font-semibold text-[#637068] hover:bg-[#f0f2ed]">Cerrar sesión</button>
        </div>
      </aside>

      <main className="min-h-screen pb-16 lg:ml-[236px] lg:pb-0">
        <header className="flex h-[68px] items-center justify-between border-b border-[#e3e6df] bg-[#fbfcf9]/90 px-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="lg:hidden"><Brand/></div>
          <p className="text-sm font-semibold text-[#2c3c33]">{empresa.nombre}</p>
          <button onClick={salir} className="text-xs font-semibold text-[#637068] lg:hidden">Salir</button>
        </header>
        <div className="mx-auto max-w-[1220px] px-4 pb-12 pt-6 sm:px-6 lg:px-8 lg:pt-8">
          {vista === "inicio" && <Inicio usuario={usuario} empresa={empresa} panel={panel} ir={setVista}/>}
          {vista === "produccion" && <Produccion panel={panel} recargarPanel={cargar} irAResultados={() => setVista("resultados")}/>}
          {vista === "resultados" && <Resultados/>}
          {vista === "datos" && <Datos alBorrar={() => setEstado({ tipo: "sin_sesion" })}/>}
        </div>
      </main>

      <nav className="fixed inset-x-0 bottom-0 z-30 grid h-16 grid-cols-4 border-t border-[#dfe3dd] bg-white/95 px-2 backdrop-blur lg:hidden">
        {menu.map(([clave, etiqueta, icono, habilitada]) => <button key={clave} disabled={!habilitada} onClick={() => setVista(clave)} className={`flex flex-col items-center justify-center gap-1 text-[10px] font-semibold disabled:opacity-40 ${vista === clave ? "text-[#235a38]" : "text-[#89938d]"}`}><Icon name={icono} size={19}/>{etiqueta.split(" ")[0]}</button>)}
      </nav>
    </div>
  );
}

export default App;
