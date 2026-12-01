import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Em desenvolvimento, /api e /auth vão para a API (uvicorn na porta 8000).
// Em produção, o IIS faz o mesmo papel.
const api = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": api,
      "/auth": api,
      "/health": api,
    },
  },
});
