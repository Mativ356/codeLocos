// «Justo aprendió de tus ventas» (Historia B) y la corrida después de cada cierre. Los pasos son una
// descripción, sin avance inventado (RF-020); la mejora es la medida por el motor, o no se muestra.
import { useEffect, useState } from "react";
import { api, ErrorApi, type Corrida } from "../api";
import { fechaCorta, fechaLarga, porcentaje } from "../formato";
import { Boton, Cargando, ErrorCaja, Etiqueta, Icon } from "../ui";

export type Diagnostico = {
  franja: "motor" | string;
  dias_historia: number;
  semanas_faltantes: number;
  manana: string;
  diagnostico: null | { mejora: number; wape_agente: number; wape_dueno: number; calibracion: [string, string]; evaluacion: [string, string]; etiqueta: string };
  conteo: Record<string, number>;
  costos: { escenario: string; texto: string; etiqueta: string };
  supuestos: string[];
  avisos: string[];
};

const ESPERA_MS = 2500;

// Lo que dice la franja «¿me sirve?»: la mejora medida, o cuántas semanas faltan para el motor.
export function TextoMejora({ d }: { d: Diagnostico }) {
  if (d.diagnostico) {
    const mejora = d.diagnostico.mejora;
    return (
      <>Se equivocó <strong data-testid="mejora" className="font-semibold text-[#335b40]">{porcentaje(Math.abs(mejora))} {mejora >= 0 ? "menos" : "más"}</strong> que repetir la semana pasada, medido del {fechaCorta(d.diagnostico.evaluacion[0])} al {fechaCorta(d.diagnostico.evaluacion[1])} <Etiqueta tipo={d.diagnostico.etiqueta}/></>
    );
  }
  return <>Con {d.dias_historia} días de historia se sugiere lo mismo que la semana pasada; faltan {d.semanas_faltantes} semanas para usar el motor completo <Etiqueta tipo="medido"/></>;
}

export default function Aprender({ alTerminar, primeraVez = false }: { alTerminar: () => void; primeraVez?: boolean }) {
  const [corrida, setCorrida] = useState<Corrida | null>(null);
  const [diagnostico, setDiagnostico] = useState<Diagnostico | null>(null);
  const [error, setError] = useState<ErrorApi | null>(null);
  const [vuelta, setVuelta] = useState(0);

  useEffect(() => {
    let vigente = true;
    let reloj: number | undefined;
    async function consultar() {
      try {
        const c = await api.get<Corrida>("/corrida");
        if (!vigente) return;
        setCorrida(c);
        if (c.estado === "listo") setDiagnostico(await api.get<Diagnostico>("/diagnostico"));
        else if (c.estado !== "fallo") reloj = window.setTimeout(consultar, ESPERA_MS);
      } catch (e) {
        if (vigente) setError(e as ErrorApi);
      }
    }
    consultar();
    return () => { vigente = false; window.clearTimeout(reloj); };
  }, [vuelta]);

  async function reintentar() {
    setError(null);
    try {
      await api.post("/corrida/reintentar");
      setDiagnostico(null);
      setVuelta((v) => v + 1);
    } catch (e) {
      setError(e as ErrorApi);
    }
  }

  const listo = corrida?.estado === "listo";
  const fallo = corrida?.estado === "fallo";
  return (
    <main className="mx-auto max-w-[700px] px-4 py-12 text-center sm:px-7 sm:py-20">
      <span className={`relative mx-auto flex h-16 w-16 items-center justify-center rounded-2xl ${fallo ? "bg-[#f6e7e4] text-[#a74e43]" : "bg-[#e3eee1] text-[#2d6741]"}`}><Icon name={fallo ? "warning" : "sparkles"} size={28}/>{!listo && !fallo && <span className="absolute -right-1 -top-1 h-3 w-3 animate-ping rounded-full bg-[#6f9b79]"/>}</span>
      <h1 className="mt-6 text-3xl font-semibold tracking-[-0.04em]">{listo ? "Justo aprendió de tus ventas" : fallo ? "No pudimos terminar de aprender" : "Justo está aprendiendo de tus ventas"}</h1>
      <p className="mx-auto mt-3 max-w-[520px] text-sm leading-relaxed text-[#748078]">{fallo ? corrida?.error ?? "La corrida falló." : "Probamos distintos modelos sin mirar el futuro y los comparamos con repetir la semana pasada."}</p>
      <div className="mt-8 rounded-3xl border border-[#dfe4dd] bg-white p-6 text-left">
        {!corrida ? <Cargando/> : (
          <div className="space-y-5">{corrida.pasos.map((texto) => (
            <div key={texto} className="flex items-center gap-3"><span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#e5f1e4] text-[#347148]"><Icon name={listo ? "check" : "clock"} size={14}/></span><span className="flex-1 text-sm font-medium">{texto}</span></div>
          ))}</div>
        )}
        {!listo && !fallo && corrida && <p className="mt-6 text-center text-xs text-[#7b867f]">Esto toma alrededor de un minuto. Puedes dejar esta pantalla abierta.</p>}
        {diagnostico && (
          <div className="mt-6 rounded-2xl bg-[#eef4eb] p-5 text-center">
            <p className="text-sm leading-relaxed text-[#4f6656]"><TextoMejora d={diagnostico}/></p>
            <p className="mt-2 text-xs text-[#6c7c71]">Producción sugerida para el {fechaLarga(diagnostico.manana)}</p>
          </div>
        )}
      </div>
      <ErrorCaja error={error}/>
      {listo && <Boton className="mx-auto mt-7" onClick={alTerminar}>{primeraVez ? "Ver mi primera producción" : "Ver la producción"} <Icon name="arrow" size={16}/></Boton>}
      {fallo && <Boton className="mx-auto mt-7" onClick={reintentar}>Reintentar</Boton>}
    </main>
  );
}
