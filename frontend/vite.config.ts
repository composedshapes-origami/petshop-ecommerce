import { reactRouter } from "@react-router/dev/vite";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

const apiTarget = process.env.API_PROXY_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [tailwindcss(), reactRouter()],
  resolve: { alias: { "~": fileURLToPath(new URL("./app", import.meta.url)) } },
  server: {
    host: true,
    port: 3000,
    // Browser calls go to same-origin /api; in dev Vite forwards them to FastAPI.
    proxy: { "/api": { target: apiTarget, changeOrigin: true } },
  },
});
