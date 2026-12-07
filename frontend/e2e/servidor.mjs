// Levanta Justo para la prueba de punta a punta (spec 006, T011): construye el frontend, crea una
// base de datos y una carpeta de archivos nuevas en una carpeta temporal, migra y corre Django en el
// puerto 8766. Sin IA (JUSTO_IA=0): la prueba no depende de la red ni gasta cuota.
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const repo = resolve(frontend, "..");
const backend = join(repo, "backend");
const python = process.env.JUSTO_PYTHON ?? [join(repo, ".venv", "Scripts", "python.exe"), join(repo, ".venv", "bin", "python")].find(existsSync) ?? "python";
const puerto = process.env.JUSTO_PUERTO ?? "8766";

const temporal = mkdtempSync(join(tmpdir(), "justo-e2e-"));
const entorno = { ...process.env, JUSTO_BD: join(temporal, "db.sqlite3"), JUSTO_MEDIA: join(temporal, "media"), JUSTO_IA: "0", PYTHONUTF8: "1" };

function correr(comando, args, cwd) {
  const r = spawnSync(comando, args, { cwd, env: entorno, stdio: "inherit", shell: process.platform === "win32" && comando === "npm" });
  if (r.status !== 0) {
    console.error(`Falló: ${comando} ${args.join(" ")}`);
    process.exit(r.status ?? 1);
  }
}

if (!process.env.JUSTO_SIN_BUILD) correr("npm", ["run", "build"], frontend);
correr(python, ["manage.py", "migrate", "--noinput"], backend);
console.log(`Base de datos de prueba en ${temporal}`);
const servidor = spawn(python, ["manage.py", "runserver", `127.0.0.1:${puerto}`, "--noreload"], { cwd: backend, env: entorno, stdio: "inherit" });
const terminar = () => servidor.kill();
process.on("SIGINT", terminar);
process.on("SIGTERM", terminar);
process.on("exit", terminar);
servidor.on("exit", (codigo) => process.exit(codigo ?? 0));
