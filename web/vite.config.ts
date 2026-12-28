import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Em desenvolvimento, /api vai para a API local (uvicorn na porta 8000), sem precisar de CORS.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", rewrite: (caminho) => caminho.replace(/^\/api/, "") },
    },
  },
  test: { environment: "node" },
});
