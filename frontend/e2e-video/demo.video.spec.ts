// Clips de pantalla para el video de la entrega (≤ 2 min, se edita en Clipchamp con cara y voz).
// Parte 1: subir el archivo y ver el veredicto. Parte 2: producción, cambio con motivo, aprobar,
// cerrar el día y resultados. La espera mientras Justo aprende queda fuera de cámara.
import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ejemplo = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..", "salida", "ejemplo");

// Un cursor visible y un círculo en cada clic: Playwright no dibuja el mouse en el video.
const CURSOR = `
  addEventListener("DOMContentLoaded", () => {
    const c = document.createElement("div");
    c.style.cssText = "position:fixed;left:0;top:0;width:18px;height:18px;margin:-2px 0 0 -2px;z-index:2147483647;pointer-events:none;transition:transform .12s ease";
    c.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24"><path d="M4 2l16 9.5-7 1.5-3.5 7z" fill="#111" stroke="#fff" stroke-width="1.5"/></svg>';
    document.body.appendChild(c);
    addEventListener("mousemove", (e) => { c.style.transform = "translate(" + e.clientX + "px," + e.clientY + "px)"; }, true);
    addEventListener("mousedown", (e) => {
      const r = document.createElement("div");
      r.style.cssText = "position:fixed;z-index:2147483646;pointer-events:none;width:34px;height:34px;border-radius:50%;border:3px solid #2f7046;left:" + (e.clientX - 17) + "px;top:" + (e.clientY - 17) + "px;opacity:.9;transition:all .45s ease-out";
      document.body.appendChild(r);
      requestAnimationFrame(() => { r.style.transform = "scale(1.8)"; r.style.opacity = "0"; });
      setTimeout(() => r.remove(), 500);
    }, true);
  });`;

async function api(context: BrowserContext, metodo: string, ruta: string, datos?: unknown) {
  // Django cambia el token al iniciar sesión: se lee de la cookie antes de cada llamada.
  if (!(await context.cookies()).some((c) => c.name === "csrftoken")) await context.request.get("/api/csrf");
  const token = (await context.cookies()).find((c) => c.name === "csrftoken")?.value ?? "";
  const r = await context.request.fetch(`/api${ruta}`, { method: metodo, headers: { "X-CSRFToken": token }, data: datos });
  expect(r.ok(), `${metodo} ${ruta}: ${await r.text()}`).toBeTruthy();
  return r.status() === 204 ? null : r.json();
}

async function pausa(page: Page, ms: number) {
  await page.waitForTimeout(ms);
}

test("clips de la demo", async ({ context }) => {
  test.setTimeout(10 * 60_000);
  await context.addInitScript(CURSOR);

  // Fuera de cámara: la cuenta y la empresa.
  await api(context, "POST", "/cuenta/registro", { nombre: "Matías Demo", correo: `demo-${Date.now()}@ejemplo.cl`, contrasena: "una-clave-larga" });
  await api(context, "PUT", "/empresa", {
    nombre: "Tienda 768 · datos reales anonimizados", rubro: "panaderia_pasteleria", modo: "produce",
    locales: [{ nombre: "768", dias: [0, 1, 2, 3, 4, 5, 6], abre: "07:00", cierra: "20:00" }],
  });

  // Parte 1: subir el archivo de la caja y ver la revisión.
  const a = await context.newPage();
  await a.goto("/");
  await expect(a.getByRole("heading", { name: "Empecemos con tus ventas" })).toBeVisible();
  await pausa(a, 1500);
  await a.getByRole("button", { name: /Subir ventas/ }).click();
  await pausa(a, 800);
  await a.getByTestId("archivo-historia").setInputFiles(join(ejemplo, "tienda_demo.csv"));
  await expect(a.getByRole("heading", { name: "Confirma tus columnas" })).toBeVisible();
  await pausa(a, 2200);
  await a.getByRole("button", { name: /Analizar archivo/ }).click();
  await expect(a.getByTestId("veredicto")).toBeVisible();
  await pausa(a, 3500);
  await a.getByRole("button", { name: /Continuar y revisar productos/ }).click();
  await expect(a.getByTestId("producto").first()).toBeVisible();
  await pausa(a, 2000);
  await a.getByRole("button", { name: /Confirmar productos/ }).click();
  await pausa(a, 2500);
  await a.close();

  // Fuera de cámara: Justo aprende (unos 20 s).
  await expect.poll(async () => (await api(context, "GET", "/corrida")).estado, { timeout: 180_000, intervals: [2000] }).toBe("listo");

  // Parte 2: la producción de mañana, un cambio con motivo, aprobar, cerrar el día y resultados.
  const b = await context.newPage();
  await b.goto("/");
  await expect(b.getByTestId("fecha-produccion")).toContainText("26 de junio de 2024");
  await pausa(b, 3500);
  await b.getByRole("button", { name: "Detalle de 116" }).click();
  await expect(b.getByRole("dialog").getByText("Ventas por día")).toBeVisible();
  await pausa(b, 3500);
  await b.getByRole("dialog").getByRole("button", { name: "Cerrar", exact: true }).click();
  await pausa(b, 600);

  const fila = b.locator('[data-testid=fila][data-producto="116"]');
  const entrada = fila.getByLabel(/^Cantidad de /);
  const valor = Number((await entrada.inputValue()).replace(",", "."));
  await entrada.click();
  await entrada.fill(String(valor + 2).replace(".", ","));
  await pausa(b, 700);
  await fila.getByLabel(/^Motivo de /).selectOption("evento");
  await pausa(b, 900);
  await fila.getByRole("button", { name: "Guardar" }).click();
  await expect(fila.getByText(/^Cambiada · /)).toBeVisible();
  await pausa(b, 1200);

  const encargo = b.getByTestId("fila").filter({ hasText: "Sin sugerencia: escribe un número" }).first();
  await encargo.getByLabel(/^Cantidad de /).click();
  await encargo.getByLabel(/^Cantidad de /).fill("1");
  await encargo.getByRole("button", { name: "Guardar" }).click();
  await pausa(b, 1200);
  await b.getByRole("button", { name: "Aprobar producción" }).click();
  await expect(b.getByRole("button", { name: "Producción aprobada" })).toBeVisible();
  await pausa(b, 2500);

  await b.getByRole("button", { name: "Cerrar el día" }).click();
  await pausa(b, 1200);
  await b.getByTestId("archivo-cierre").setInputFiles(join(ejemplo, "dia_2024-06-26.csv"));
  await expect(b.getByText("LISTO")).toBeVisible();
  await pausa(b, 1000);
  await b.getByRole("button", { name: "Sí, produje eso" }).click();
  await pausa(b, 800);
  await b.getByRole("button", { name: /Revisar cierre deducido/ }).click();
  await expect(b.getByRole("dialog").getByRole("heading", { name: "Así resultó el día" })).toBeVisible();
  await pausa(b, 3500);
  await b.getByRole("button", { name: /Guardar cierre del día/ }).click();
  await expect(b.getByTestId("fecha-resultados")).toContainText("26 de junio de 2024");
  await pausa(b, 4000);
  await b.close();
});
