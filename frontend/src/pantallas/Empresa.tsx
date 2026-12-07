// «Configura tu empresa», 2 pasos (Historia A). Las opciones salen de `/api/opciones`.
import { useEffect, useState } from "react";
import { api, ErrorApi, type Opciones } from "../api";
import type { Usuario } from "../App";
import { Boton, Brand, Campo, Cargando, ENTRADA, ErrorCaja, Icon } from "../ui";

const DIAS = ["L", "M", "M", "J", "V", "S", "D"]; // 0 = lunes, como la API

export default function Empresa({ usuario, alTerminar }: { usuario: Usuario; alTerminar: () => void }) {
  const [paso, setPaso] = useState(1);
  const [opciones, setOpciones] = useState<Opciones | null>(null);
  const [error, setError] = useState<ErrorApi | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [empresa, setEmpresa] = useState({ nombre: "", rubro: "", modo: "" });
  const [local, setLocal] = useState({ nombre: "", dias: [0, 1, 2, 3, 4, 5], abre: "07:00", cierra: "20:00" });

  useEffect(() => {
    api.get<Opciones>("/opciones").then((o) => {
      setOpciones(o);
      setEmpresa((e) => ({ ...e, rubro: o.rubros[0]?.codigo ?? "", modo: o.modos[0]?.codigo ?? "" }));
    }).catch(setError);
  }, []);

  async function guardar() {
    setEnviando(true);
    setError(null);
    try {
      await api.put("/empresa", { ...empresa, locales: [local] });
      alTerminar();
    } catch (e) {
      setError(e as ErrorApi);
      const campos = (e as ErrorApi).campos ?? {};
      if (campos.nombre || campos.rubro || campos.modo) setPaso(1);
    } finally {
      setEnviando(false);
    }
  }

  const campos = error?.campos ?? {};
  const camposLocal = (campos.locales as unknown as Array<Record<string, string[]>> | undefined)?.[0] ?? {};

  return (
    <div className="min-h-screen bg-[#f6f7f3]">
      <header className="flex h-16 items-center justify-between border-b border-[#e1e5de] bg-white px-5 sm:px-8"><Brand/><span className="text-xs text-[#7a857e]">Paso {paso} de 2</span></header>
      <main className="mx-auto max-w-[620px] px-5 py-10 sm:py-16">
        <div className="mb-10 flex gap-2"><span className="h-1 flex-1 rounded-full bg-[#2c6942]"/><span className={`h-1 flex-1 rounded-full ${paso === 2 ? "bg-[#2c6942]" : "bg-[#dfe4dd]"}`}/></div>
        <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#65806d]">Hola, {usuario.nombre.split(" ")[0]} · configura tu empresa</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-[-0.04em]">{paso === 1 ? "Cuéntanos sobre tu negocio" : "¿Cuándo abre tu local?"}</h1>
        <p className="mt-2 text-sm leading-relaxed text-[#758179]">{paso === 1 ? "El rubro define los costos que usa Justo para decidir cuánto producir." : "Usaremos estos horarios para distinguir días cerrados de días sin ventas."}</p>
        {!opciones ? <Cargando/> : (
          <div className="mt-8 rounded-2xl border border-[#dfe3dd] bg-white p-5 shadow-sm sm:p-7">
            {paso === 1 ? (
              <div className="space-y-5">
                <Campo etiqueta="Nombre de la empresa" error={campos.nombre}><input name="empresa" value={empresa.nombre} onChange={(e) => setEmpresa({ ...empresa, nombre: e.target.value })} placeholder="Nombre de tu negocio" className={ENTRADA}/></Campo>
                <Campo etiqueta="¿Qué vendes?" error={campos.rubro}><select name="rubro" value={empresa.rubro} onChange={(e) => setEmpresa({ ...empresa, rubro: e.target.value })} className={ENTRADA}>{opciones.rubros.map((r) => <option key={r.codigo} value={r.codigo}>{r.nombre}</option>)}</select></Campo>
                <div><span className="mb-2 block text-xs font-semibold">¿Cómo funciona tu negocio?</span><div className="grid gap-2 sm:grid-cols-3">{opciones.modos.map((m) => <button type="button" key={m.codigo} onClick={() => setEmpresa({ ...empresa, modo: m.codigo })} className={`rounded-xl border px-3 py-3 text-sm font-medium ${empresa.modo === m.codigo ? "border-[#4f7b5e] bg-[#edf4ed] text-[#28553a]" : "border-[#dde2dc] text-[#66736b]"}`}>{m.nombre}</button>)}</div></div>
              </div>
            ) : (
              <div className="space-y-5">
                <Campo etiqueta="Nombre del local (como aparece en tu archivo de ventas)" error={camposLocal.nombre}><input name="local" value={local.nombre} onChange={(e) => setLocal({ ...local, nombre: e.target.value })} placeholder="Providencia" className={ENTRADA}/></Campo>
                <div><span className="mb-2 block text-xs font-semibold">Días de atención</span><div className="grid grid-cols-7 gap-1.5">{DIAS.map((dia, i) => {
                  const activo = local.dias.includes(i);
                  return <button type="button" key={i} onClick={() => setLocal({ ...local, dias: activo ? local.dias.filter((d) => d !== i) : [...local.dias, i].sort() })} className={`aspect-square rounded-lg text-xs font-semibold ${activo ? "bg-[#285f3d] text-white" : "border border-[#dce1db] text-[#8c958f]"}`}>{dia}</button>;
                })}</div>{camposLocal.dias && <span className="mt-1 block text-[11px] text-[#a85145]">{camposLocal.dias[0]}</span>}</div>
                <div className="grid grid-cols-2 gap-3"><Campo etiqueta="Abre" error={camposLocal.abre}><input type="time" value={local.abre} onChange={(e) => setLocal({ ...local, abre: e.target.value })} className={ENTRADA}/></Campo><Campo etiqueta="Cierra" error={camposLocal.cierra}><input type="time" value={local.cierra} onChange={(e) => setLocal({ ...local, cierra: e.target.value })} className={ENTRADA}/></Campo></div>
              </div>
            )}
          </div>
        )}
        {error && <ErrorCaja error={error}/>}
        <div className="mt-6 flex justify-between">{paso === 2 ? <Boton tipo="texto" onClick={() => setPaso(1)}>Volver</Boton> : <span/>}<Boton disabled={enviando || !opciones || (paso === 1 ? !empresa.nombre.trim() : !local.nombre.trim())} onClick={() => paso === 1 ? setPaso(2) : guardar()}>{paso === 1 ? "Continuar" : "Ir a mi panel"}<Icon name="arrow" size={16}/></Boton></div>
      </main>
    </div>
  );
}
