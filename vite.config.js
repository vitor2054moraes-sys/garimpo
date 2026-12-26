import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Para mexer na tela: `python servidor.py --sem-abrir` numa janela e `npm run dev` em outra.
export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", proxy: { "/api": { target: "http://127.0.0.1:8780", changeOrigin: true, headers: { origin: "http://127.0.0.1:8780" } } } },
});
