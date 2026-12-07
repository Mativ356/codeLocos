// Números y fechas en formato chileno. Solo da forma: las cifras vienen de la API.

const DIAS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
  "octubre", "noviembre", "diciembre"];

export function numero(valor: number | null | undefined, decimales = 1): string {
  if (valor === null || valor === undefined || Number.isNaN(valor)) return "—";
  const redondeado = Number(valor.toFixed(decimales));
  return redondeado.toLocaleString("es-CL", { maximumFractionDigits: decimales });
}

export function porcentaje(fraccion: number | null | undefined): string {
  if (fraccion === null || fraccion === undefined) return "—";
  return `${numero(fraccion * 100, 1)} %`;
}

function partes(iso: string) {
  const [a, m, d] = iso.slice(0, 10).split("-").map(Number);
  return { a, m, d, fecha: new Date(Date.UTC(a, m - 1, d)) };
}

// «26-06-2024», como la planilla y los textos de la API.
export function fechaCorta(iso: string | null | undefined): string {
  if (!iso) return "—";
  const { a, m, d } = partes(iso);
  return `${String(d).padStart(2, "0")}-${String(m).padStart(2, "0")}-${a}`;
}

// «miércoles 26 de junio de 2024».
export function fechaLarga(iso: string | null | undefined): string {
  if (!iso) return "—";
  const { a, m, d, fecha } = partes(iso);
  return `${DIAS[fecha.getUTCDay()]} ${d} de ${MESES[m - 1]} de ${a}`;
}

export function horaChile(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString("es-CL", { timeZone: "America/Santiago", hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit" });
}

export function plural(n: number, uno: string, varios: string): string {
  return `${numero(n, 0)} ${n === 1 ? uno : varios}`;
}
