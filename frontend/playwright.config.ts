// Prueba de punta a punta (spec 006, T011): la demo completa contra Django real, sin datos simulados.
import { defineConfig, devices } from "@playwright/test";

const puerto = process.env.JUSTO_PUERTO ?? "8766";

export default defineConfig({
  testDir: "./e2e",
  timeout: 6 * 60_000,
  expect: { timeout: 15_000 },
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: `http://127.0.0.1:${puerto}`, trace: "retain-on-failure", locale: "es-CL", timezoneId: "America/Santiago" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1366, height: 900 } } }],
  webServer: {
    command: "node e2e/servidor.mjs",
    url: `http://127.0.0.1:${puerto}/api/csrf`,
    timeout: 180_000,
    reuseExistingServer: false,
    stdout: "pipe",
    stderr: "pipe",
  },
});
