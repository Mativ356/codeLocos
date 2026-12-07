// Cliente de la API (spec 006, D2). Sesión por cookie y CSRF por cabecera, como dice el contrato
// de la spec 004 («Reglas comunes»). Los mensajes para la persona vienen listos de la API.

export class ErrorApi extends Error {
  status: number;
  error: string;
  campos: Record<string, string[]>;
  datos: Record<string, unknown>;

  constructor(status: number, datos: Record<string, unknown>) {
    const mensaje =
      (typeof datos.mensaje === "string" && datos.mensaje) ||
      primerCampo(datos.campos) ||
      "Algo falló. Inténtalo de nuevo.";
    super(mensaje);
    this.status = status;
    this.error = typeof datos.error === "string" ? datos.error : "error";
    this.campos = (datos.campos as Record<string, string[]>) ?? {};
    this.datos = datos;
  }
}

function primerCampo(campos: unknown): string | null {
  if (!campos || typeof campos !== "object") return null;
  for (const mensajes of Object.values(campos as Record<string, unknown>)) {
    if (Array.isArray(mensajes) && typeof mensajes[0] === "string") return mensajes[0];
  }
  return null;
}

function cookie(nombre: string): string | null {
  const par = document.cookie.split("; ").find((c) => c.startsWith(`${nombre}=`));
  return par ? decodeURIComponent(par.split("=")[1]) : null;
}

async function csrf(): Promise<string> {
  let valor = cookie("csrftoken");
  if (!valor) {
    await fetch("/api/csrf", { credentials: "same-origin" });
    valor = cookie("csrftoken");
  }
  return valor ?? "";
}

type Metodo = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export async function pedir<T = any>(metodo: Metodo, ruta: string, cuerpo?: unknown): Promise<T> {
  const cabeceras: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;
  if (metodo !== "GET") cabeceras["X-CSRFToken"] = await csrf();
  if (cuerpo instanceof FormData) body = cuerpo;
  else if (cuerpo !== undefined) {
    cabeceras["Content-Type"] = "application/json";
    body = JSON.stringify(cuerpo);
  }
  let respuesta: Response;
  try {
    respuesta = await fetch(`/api${ruta}`, { method: metodo, headers: cabeceras, body, credentials: "same-origin" });
  } catch {
    throw new ErrorApi(0, { error: "sin_conexion", mensaje: "No pudimos conectarnos con Justo. Revisa tu conexión e inténtalo de nuevo." });
  }
  if (respuesta.status === 204) return undefined as T;
  const texto = await respuesta.text();
  let datos: any = {};
  try {
    datos = texto ? JSON.parse(texto) : {};
  } catch {
    datos = { error: "respuesta_rara", mensaje: "Algo falló de nuestro lado. Inténtalo de nuevo." };
  }
  if (!respuesta.ok) throw new ErrorApi(respuesta.status, datos);
  return datos as T;
}

export const api = {
  get: <T = any>(ruta: string) => pedir<T>("GET", ruta),
  post: <T = any>(ruta: string, cuerpo?: unknown) => pedir<T>("POST", ruta, cuerpo ?? {}),
  put: <T = any>(ruta: string, cuerpo: unknown) => pedir<T>("PUT", ruta, cuerpo),
  patch: <T = any>(ruta: string, cuerpo: unknown) => pedir<T>("PATCH", ruta, cuerpo),
  delete: <T = any>(ruta: string) => pedir<T>("DELETE", ruta),
  subir: <T = any>(ruta: string, archivo: File) => {
    const datos = new FormData();
    datos.append("archivo", archivo);
    return pedir<T>("POST", ruta, datos);
  },
};

// Las descargas son enlaces normales: la cookie de sesión va sola.
export const descarga = (ruta: string) => `/api${ruta}`;

// --- Tipos de lo que la app usa del contrato -----------------------------------------------

export type Etiqueta = "medido" | "estimado" | "supuesto" | "ilustrativo";
export type Cifra = { valor: number | null; etiqueta: Etiqueta };

export type Paso =
  | "subir_ventas"
  | "confirmar_columnas"
  | "revisar_productos"
  | "aprendiendo"
  | "aprobar"
  | "cerrar_dia"
  | "fallo";

export type Panel = {
  paso: Paso;
  fecha: string | null;
  disponible: { subir_ventas: boolean; produccion: boolean; resultados: boolean; datos: boolean };
  archivo: { id: number; estado: string } | null;
  corrida: Corrida | null;
  produccion: { id: number; fecha: string; estado: string } | null;
  ultimo_cierre: { id: number; fecha: string; no_abrio: boolean; se_puede_volver_a_cerrar: boolean } | null;
  requisitos: { dias_minimos: number; dias_motor: number; texto: string; columnas: string[]; columnas_opcionales: string[] };
  avisos: string[];
};

export type Corrida = {
  id: number;
  estado: "en_cola" | "aprendiendo" | "listo" | "fallo";
  error: string | null;
  pasos: string[];
};

export type Opcion = { codigo: string; nombre: string };
export type Opciones = { rubros: Opcion[]; modos: Opcion[]; motivos_cambio: Opcion[]; motivos_dia_raro: Opcion[] };

export type Local = { id?: number; nombre: string; dias: number[]; abre: string; cierra: string };
export type Empresa = {
  nombre: string;
  rubro: string;
  modo: string;
  locales: Local[];
  costos?: { escenario: string; texto: string; etiqueta: Etiqueta };
};
