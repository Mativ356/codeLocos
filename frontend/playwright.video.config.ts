// Graba el video de la demo (entrega del hackathon): el mismo recorrido de la prueba de punta a
// punta, más lento y con subtítulos. `npx playwright test -c playwright.video.config.ts`.
import { defineConfig, devices } from "@playwright/test";

const puerto = "8767";

export default defineConfig({
  testDir: "./e2e-video",
  outputDir: "./video-results",
  timeout: 5 * 60_000,
  expect: { timeout: 60_000 },
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${puerto}`,
    locale: "es-CL",
    timezoneId: "America/Santiago",
    video: { mode: "on", size: { width: 1280, height: 720 } },
  },
  projects: [{ name: "video", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 } }],
  webServer: {
    command: "node e2e/servidor.mjs",
    url: `http://127.0.0.1:${puerto}/api/csrf`,
    timeout: 180_000,
    reuseExistingServer: false,
    env: { JUSTO_PUERTO: puerto, JUSTO_SIN_BUILD: "1" },
    stdout: "pipe",
    stderr: "pipe",
  },
});
