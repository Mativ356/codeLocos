// Registro e inicio de sesión (Historia A). Del diseño se quitan el ingreso con otra cuenta,
// la recuperación de contraseña y las cifras de marketing, que no existen (spec 006, RF-001 y RF-003).
import { useState, type FormEvent } from "react";
import { api, ErrorApi } from "../api";
import { Brand, Campo, ENTRADA, ErrorCaja, Icon } from "../ui";

export default function Cuenta({ alEntrar }: { alEntrar: () => void }) {
  const [registrando, setRegistrando] = useState(true);
  const [verContrasena, setVerContrasena] = useState(false);
  const [datos, setDatos] = useState({ nombre: "", correo: "", contrasena: "" });
  const [error, setError] = useState<ErrorApi | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    setEnviando(true);
    setError(null);
    try {
      if (registrando) await api.post("/cuenta/registro", datos);
      else await api.post("/cuenta/sesion", { correo: datos.correo, contrasena: datos.contrasena });
      alEntrar();
    } catch (e) {
      setError(e instanceof ErrorApi ? e : new ErrorApi(0, { mensaje: String(e) }));
      if (e instanceof ErrorApi && e.error === "correo_existe") setRegistrando(false);
    } finally {
      setEnviando(false);
    }
  }

  const cambiar = (campo: keyof typeof datos) => (e: React.ChangeEvent<HTMLInputElement>) => setDatos((d) => ({ ...d, [campo]: e.target.value }));
  const campos = error?.campos ?? {};

  return (
    <div className="min-h-screen bg-[#f7f8f4] lg:grid lg:grid-cols-[1.05fr_0.95fr]">
      <section className="relative hidden min-h-screen overflow-hidden bg-[#173f2a] p-12 text-white lg:flex lg:flex-col">
        <div className="absolute -right-28 -top-20 h-80 w-80 rounded-full border border-white/10"/>
        <div className="absolute -right-8 -top-4 h-48 w-48 rounded-full border border-white/10"/>
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white text-[#173f2a]">
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none"><path d="M6 6.5c3.7 0 6 2.1 6 5.5 0-3.4 2.3-5.5 6-5.5 0 5.5-2 8.5-6 9.5-4-1-6-4-6-9.5Z" fill="currentColor"/><path d="M12 11.5V20" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
          </div>
          <span className="text-[23px] font-bold tracking-[-0.04em]">justo</span>
        </div>
        <div className="relative my-auto max-w-[540px]">
          <span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1.5 text-xs font-semibold text-[#d7e7d9]"><Icon name="sparkles" size={14}/> Producción inteligente, decisiones humanas</span>
          <h1 className="mt-7 text-5xl font-semibold leading-[1.08] tracking-[-0.045em]">Produce lo justo.<br/>Vende más. Bota menos.</h1>
          <p className="mt-6 max-w-[470px] text-[17px] leading-relaxed text-[#bed0c3]">Justo aprende de tus ventas y te ayuda a decidir cuánto producir mañana, producto por producto.</p>
          <div className="mt-11 grid max-w-[500px] grid-cols-3 gap-3">
            {[["Medido", "contra repetir la semana pasada"], ["Tú decides", "nada se produce sin tu aprobación"], ["Privado", "tus datos no se mezclan"]].map(([titulo, texto]) => (
              <div key={titulo} className="rounded-2xl border border-white/10 bg-white/[0.06] p-4"><p className="text-lg font-semibold">{titulo}</p><p className="mt-1 text-xs text-[#a9c0af]">{texto}</p></div>
            ))}
          </div>
        </div>
        <p className="text-xs text-[#89a492]">Tus datos son privados y nunca se mezclan con los de otra empresa.</p>
      </section>

      <section className="flex min-h-screen items-center justify-center px-5 py-8 sm:px-10">
        <div className="w-full max-w-[420px]">
          <div className="mb-10 flex justify-center lg:hidden"><Brand/></div>
          <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#718078]">{registrando ? "Comienza" : "Bienvenido de vuelta"}</p>
          <h2 className="mt-2 text-[32px] font-semibold tracking-[-0.04em] text-[#17261e]">{registrando ? "Crea tu cuenta" : "Inicia sesión"}</h2>
          <p className="mt-2 text-sm text-[#748078]">{registrando ? "Después defines tu empresa en 2 pasos." : "Ingresa para preparar la producción."}</p>

          <form onSubmit={enviar} className="mt-8 space-y-4">
            {registrando && <Campo etiqueta="Nombre" error={campos.nombre}><input name="nombre" required value={datos.nombre} onChange={cambiar("nombre")} placeholder="Tu nombre y apellido" className={ENTRADA}/></Campo>}
            <Campo etiqueta="Correo" error={campos.correo}><input name="correo" required type="email" value={datos.correo} onChange={cambiar("correo")} placeholder="tu@empresa.cl" className={ENTRADA}/></Campo>
            <Campo etiqueta="Contraseña" error={campos.contrasena}>
              <div className="relative"><input name="contrasena" required type={verContrasena ? "text" : "password"} value={datos.contrasena} onChange={cambiar("contrasena")} placeholder="Al menos 8 caracteres" className={`${ENTRADA} pr-16`}/><button type="button" onClick={() => setVerContrasena((v) => !v)} className="absolute right-3 top-1/2 -translate-y-1/2 text-[11px] font-semibold text-[#66746c]">{verContrasena ? "Ocultar" : "Mostrar"}</button></div>
            </Campo>
            {error && Object.keys(campos).length === 0 && <ErrorCaja error={error}/>}
            <button type="submit" disabled={enviando} className="mt-2 flex w-full items-center justify-center gap-2 rounded-xl bg-[#173f2a] px-4 py-3.5 text-sm font-semibold text-white transition hover:bg-[#0f3520] disabled:bg-[#799182]">{registrando ? "Crear cuenta" : "Iniciar sesión"}<Icon name="arrow" size={16}/></button>
          </form>
          <p className="mt-7 text-center text-sm text-[#748078]">{registrando ? "¿Ya tienes una cuenta?" : "¿Aún no tienes una cuenta?"} <button onClick={() => { setRegistrando((v) => !v); setError(null); }} className="font-semibold text-[#285b3b]">{registrando ? "Inicia sesión" : "Créala"}</button></p>
        </div>
      </section>
    </div>
  );
}
