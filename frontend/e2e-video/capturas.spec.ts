// Capturas de la panadería de ejemplo (datos inventados) para la lámina «Demo» de la entrega.
// `npx playwright test -c playwright.video.config.ts capturas` (sin IA: columnas y duración a mano).
import { expect, test, type BrowserContext } from "@playwright/test";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const aqui = dirname(fileURLToPath(import.meta.url));
const panaderia = resolve(aqui, "..", "..", "salida", "ejemplo", "panaderia");
const destino = process.env.JUSTO_CAPTURAS ?? resolve(aqui, "..", "video-results", "capturas");

test.use({ video: "off", viewport: { width: 1366, height: 860 } });

async function api(context: BrowserContext, metodo: string, ruta: string, datos?: unknown) {
  // Django cambia el token al iniciar sesión: se lee de la cookie antes de cada llamada.
  if (!(await context.cookies()).some((c) => c.name === "csrftoken")) await context.request.get("/api/csrf");
  const token = (await context.cookies()).find((c) => c.name === "csrftoken")?.value ?? "";
  const r = await context.request.fetch(`/api${ruta}`, { method: metodo, headers: { "X-CSRFToken": token }, data: datos });
  expect(r.ok(), `${metodo} ${ruta}: ${await r.text()}`).toBeTruthy();
  return r.status() === 204 ? null : r.json();
}

test("capturas de la panadería", async ({ context, page }) => {
  test.setTimeout(6 * 60_000);
  await api(context, "POST", "/cuenta/registro", { nombre: "Camila Rojas", correo: `panaderia-${Date.now()}@ejemplo.cl`, contrasena: "una-clave-larga" });
  await api(context, "PUT", "/empresa", {
    nombre: "Panadería de ejemplo (datos inventados)", rubro: "panaderia_pasteleria", modo: "produce",
    locales: [{ nombre: "Centro", dias: [0, 1, 2, 3, 4, 5, 6], abre: "07:00", cierra: "20:00" }],
  });
  const foto = (nombre: string) => page.screenshot({ path: join(destino, `${nombre}.png`) });

  await page.goto("/");
  await page.getByRole("button", { name: /Subir ventas/ }).click();
  await page.getByTestId("archivo-historia").setInputFiles(join(panaderia, "panaderia_historia.csv"));
  await expect(page.getByRole("heading", { name: "Confirma tus columnas" })).toBeVisible();
  for (const [dato, columna] of [["Fecha", "Fec. Emisión"], ["Producto", "Glosa"], ["Cantidad", "Unidades"], ["Local", "Sucursal"], ["Categoría", "Familia"]]) {
    await page.getByLabel(dato, { exact: true }).selectOption(columna);
  }
  await expect(page.locator("tbody tr").first()).toBeVisible();
  await foto("p-columnas");
  await page.getByRole("button", { name: /Analizar archivo/ }).click();
  await expect(page.getByTestId("veredicto")).toBeVisible();
  await foto("p-veredicto");

  const { productos } = await api(context, "GET", "/productos");
  const varios = productos.filter((p: { nombre: string }) => ["Kuchen de manzana", "Torta tres leches", "Pie de limón"].includes(p.nombre)).map((p: { id: number }) => p.id);
  await api(context, "PATCH", "/productos", { ids: varios, duracion: "varios_dias" });
  await page.getByRole("button", { name: /Continuar y revisar productos/ }).click();
  await expect(page.getByTestId("producto").first()).toBeVisible();
  await foto("p-productos");
  await page.getByRole("button", { name: /Confirmar productos/ }).click();
  await expect(page.getByRole("button", { name: /Ver mi primera producción/ })).toBeVisible({ timeout: 150_000 });
  await foto("p-aprendio");
  await page.getByRole("button", { name: /Ver mi primera producción/ }).click();

  await expect(page.getByTestId("fecha-produccion")).toContainText("26 de junio de 2024");
  const encargo = page.locator('[data-testid=fila][data-producto="Bandeja de sándwiches"]');
  await encargo.getByLabel(/^Cantidad de /).fill("12");
  await encargo.getByRole("button", { name: "Guardar" }).click();
  await expect(encargo.getByText("el número es tuyo")).toBeVisible();
  await foto("p-produccion");
  await page.getByRole("button", { name: "Detalle de Hallulla" }).click();
  await expect(page.getByRole("dialog").getByText("Ventas por día")).toBeVisible();
  await page.mouse.move(1180, 520);
  await page.waitForTimeout(400);
  await foto("p-detalle");
  await page.getByRole("dialog").getByRole("button", { name: "Cerrar", exact: true }).click();

  await page.getByRole("button", { name: "Aprobar producción" }).click();
  await expect(page.getByRole("button", { name: "Producción aprobada" })).toBeVisible();
  await page.getByRole("button", { name: "Cerrar el día" }).click();
  await page.getByTestId("archivo-cierre").setInputFiles(join(panaderia, "panaderia_dia_2024-06-26.csv"));
  await expect(page.getByText("LISTO")).toBeVisible();
  await page.getByRole("button", { name: "Sí, produje eso" }).click();
  await page.getByRole("button", { name: /Revisar cierre deducido/ }).click();
  await expect(page.getByRole("dialog").getByRole("heading", { name: "Así resultó el día" })).toBeVisible();
  await foto("p-cierre");
  await page.getByRole("button", { name: /Guardar cierre del día/ }).click();
  await expect(page.getByTestId("fecha-resultados")).toContainText("26 de junio de 2024");
  await foto("p-resultados");
});
