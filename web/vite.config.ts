import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The SPA is served under /app in production (FastAPI mounts web/dist at /app).
// API + health are forwarded to the FastAPI backend in dev.
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    proxy: {
      "/operator": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
      "/health": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
