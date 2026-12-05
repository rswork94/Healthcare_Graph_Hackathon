import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// 127.0.0.1, never "localhost": Node may resolve localhost to ::1 only, and uvicorn listens on IPv4.
// Ports 8000 and 5173 belong to another project; hcgraph uses 8100 (API) and 5174 (dev server).
const API = "http://127.0.0.1:8100";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "/",
  server: {
    host: "127.0.0.1",
    port: 5174,
    strictPort: true,
    proxy: {
      "/api": API,
      "/healthz": API,
      "/readyz": API,
      "/metrics": API,
    },
  },
  preview: { host: "127.0.0.1", port: 5174, strictPort: true },
  build: {
    outDir: "dist",
    sourcemap: false,
    chunkSizeWarningLimit: 1600,
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
