// La demo completa (spec 006, SC-001 a SC-004): registro → empresa → historia → productos → aprender
// → producción del 26-06-2024 → cambio con motivo → aprobar → cierre → resultados → producción del 27.
import { expect, test, type Page } from "@playwright/test";
import { readdirSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const aqui = dirname(fileURLToPath(import.meta.url));
const ejemplo = resolve(aqui, "..", "..", "salida", "ejemplo");
const APRENDER_MS = 150_000;
// Con JUSTO_CAPTURAS=<carpeta> guarda una captura de cada pantalla (para revisar el diseño y la entrega).
const capturas = process.env.JUSTO_CAPTURAS;
let numeroCaptura = 0;
async function captura(page: Page, nombre: string) {
  if (!capturas) return;
  numeroCaptura += 1;
  await page.screenshot({ path: join(capturas, `${String(numeroCaptura).padStart(2, "0")}-${nombre}.png`), fullPage: true });
}

async function cambiarUnaCantidad(page: Page) {
  const entradas = page.getByLabel(/^Cantidad de /);
  const n = await entradas.count();
  for (let i = 0; i < n; i++) {
    const entrada = entradas.nth(i);
    const valor = await entrada.inputValue();
    if (!valor) continue;
    const producto = (await entrada.getAttribute("aria-label"))!.replace("Cantidad de ", "");
    const fila = page.locator(`[data-testid=fila][data-producto="${producto}"]`);
    await entrada.fill(String(Number(valor.replace(",", ".")) + 2).replace(".", ","));
    await fila.getByLabel(/^Motivo de /).selectOption("evento");
    await fila.getByRole("button", { name: "Guardar" }).click();
    await expect(fila.getByText(/^Cambiada · /)).toBeVisible();
    return;
  }
  throw new Error("No hay ninguna fila con sugerencia para cambiar");
}

// Las filas sin sugerencia necesitan un número de la persona antes de aprobar (RF-029).
async function completarSinSugerencia(page: Page) {
  const filas = page.getByTestId("fila").filter({ hasText: "Sin sugerencia: escribe un número" });
  const n = await filas.count();
  for (let i = 0; i < n; i++) {
    const fila = filas.nth(0); // al guardar, la fila deja de estar en el filtro
    await fila.getByLabel(/^Cantidad de /).fill("1");
    await fila.getByRole("button", { name: "Guardar" }).click();
    await expect(page.getByTestId("fila").filter({ hasText: "Sin sugerencia: escribe un número" })).toHaveCount(n - i - 1);
  }
}

test("la demo de punta a punta con datos reales", async ({ page }) => {
  await page.goto("/");

  // Historia A: cuenta y empresa.
  await expect(page.getByText("Continuar con Google")).toHaveCount(0);
  await captura(page, "cuenta");
  await page.locator("input[name=nombre]").fill("Persona Demo");
  await page.locator("input[name=correo]").fill(`demo-${Date.now()}@ejemplo.cl`);
  await page.locator("input[name=contrasena]").fill("una-clave-larga");
  await page.getByRole("button", { name: "Crear cuenta" }).click();
  await page.locator("input[name=empresa]").fill("Tienda de la demo");
  await page.getByRole("button", { name: "Continuar" }).click();
  await page.locator("input[name=local]").fill("768");
  await captura(page, "empresa");
  await page.getByRole("button", { name: "Ir a mi panel" }).click();

  // Historia B: la historia, las columnas, el veredicto, los productos y aprender.
  await captura(page, "panel-vacio");
  await page.getByRole("button", { name: /Subir ventas/ }).click();
  await page.getByTestId("archivo-historia").setInputFiles(join(ejemplo, "tienda_demo.csv"));
  await expect(page.getByRole("heading", { name: "Confirma tus columnas" })).toBeVisible();
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await captura(page, "columnas");
  await page.getByRole("button", { name: /Analizar archivo/ }).click();
  await expect(page.getByTestId("veredicto")).not.toHaveText("Rechazado");
  await expect(page.getByTestId("explicacion")).not.toBeEmpty();
  await captura(page, "veredicto");
  await page.getByRole("button", { name: /Continuar y revisar productos/ }).click();
  await expect(page.getByTestId("producto").first()).toBeVisible();
  await captura(page, "productos");
  await page.getByRole("button", { name: /Confirmar productos/ }).click();
  await expect(page.getByRole("button", { name: /Ver mi primera producción/ })).toBeVisible({ timeout: APRENDER_MS });
  await expect(page.getByTestId("mejora")).toContainText("%");
  await captura(page, "aprendio");
  await page.getByRole("button", { name: /Ver mi primera producción/ }).click();

  // Historia C: la producción del 26-06-2024, un cambio con motivo y la aprobación.
  await expect(page.getByTestId("fecha-produccion")).toContainText("26 de junio de 2024");
  await cambiarUnaCantidad(page);
  await completarSinSugerencia(page);
  await captura(page, "produccion");
  await page.getByRole("button", { name: "Aprobar producción" }).click();
  await expect(page.getByRole("button", { name: "Producción aprobada" })).toBeVisible();

  // Historia D: cerrar el día con el archivo de la caja y ver cómo resultó.
  await captura(page, "aprobada");
  await page.getByRole("button", { name: "Cerrar el día" }).click();
  await page.getByTestId("archivo-cierre").setInputFiles(join(ejemplo, "dia_2024-06-26.csv"));
  await expect(page.getByText("LISTO")).toBeVisible();
  await page.getByRole("button", { name: "Sí, produje eso" }).click();
  await captura(page, "cierre-1");
  await page.getByRole("button", { name: /Revisar cierre deducido/ }).click();
  await expect(page.getByRole("dialog").getByRole("heading", { name: "Así resultó el día" })).toBeVisible();
  await captura(page, "cierre-2");
  await page.getByRole("button", { name: /Guardar cierre del día/ }).click();
  await expect(page.getByTestId("fecha-resultados")).toContainText("26 de junio de 2024");

  await captura(page, "resultados");

  // El día siguiente: Justo vuelve a aprender y sugiere el 27-06-2024.
  await page.getByRole("button", { name: "Producción", exact: true }).click();
  await expect(page.getByRole("button", { name: /Ver la producción/ })).toBeVisible({ timeout: APRENDER_MS });
  await page.getByRole("button", { name: /Ver la producción/ }).click();
  await expect(page.getByTestId("fecha-produccion")).toContainText("27 de junio de 2024");
  await captura(page, "produccion-dia-2");
  if (capturas) {
    await page.getByRole("button", { name: /^Detalle de / }).first().click();
    await expect(page.getByRole("dialog").getByText("Ventas por día", { exact: false })).toBeVisible();
    await page.waitForTimeout(500);
    await captura(page, "detalle");
    await page.getByRole("dialog").getByRole("button", { name: "Cerrar", exact: true }).click();
    await page.getByRole("button", { name: "Inicio", exact: true }).click();
    await captura(page, "inicio");
    await page.getByRole("button", { name: "Datos de venta", exact: true }).click();
    await expect(page.getByText("Historia", { exact: true }).first()).toBeVisible();
    await captura(page, "datos");
  }
});

// SC-004: ninguna cifra ni función inventada del diseño queda en la app.
test("sin las cifras ni funciones inventadas del diseño", () => {
  const prohibidas = ["Continuar con Google", "La olvidaste", "18% menos error", "4 min", "Margen 46%", "Martes 18 de junio",
    "Tu equipo ya puede consultarla", "16:35", "8 semanas", "100%", "Catalina", "La Espiga", "Equipo", "Configuración"];
  const src = resolve(aqui, "..", "src");
  const archivos = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? archivos(join(dir, e.name)) : [join(dir, e.name)]);
  for (const archivo of archivos(src)) {
    const texto = readFileSync(archivo, "utf8");
    for (const p of prohibidas) expect(texto.includes(p), `${p} en ${archivo}`).toBe(false);
  }
});
