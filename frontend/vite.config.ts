// El proyecto de Figma Make sin sus plugins (spec 006, D1). `/api` va al Django local, así la
// cookie de sesión y la de CSRF son del mismo origen.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
