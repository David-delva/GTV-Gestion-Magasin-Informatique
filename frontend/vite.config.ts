import { readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

const paquet = JSON.parse(readFileSync(new URL("./package.json", import.meta.url), "utf-8")) as { version: string };

/** Bibliothèques regroupées dans des fichiers séparés, chargés seulement quand un écran en a besoin. */
const GROUPES: Record<string, string[]> = {
  graphiques: ["recharts", "d3-", "victory-vendor", "lodash", "react-smooth", "decimal.js-light", "eventemitter3"],
  codebarre: ["jsbarcode"],
};

// DEV : proxy /api -> FastAPI (127.0.0.1:8000), même origine => pas de CORS.
// PROD : le dossier dist est servi par FastAPI.
export default defineConfig({
  plugins: [react()],
  base: "./",
  define: {
    __APP_VERSION__: JSON.stringify(paquet.version),
  },
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: false },
    },
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    restoreMocks: true,
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes("node_modules")) return undefined;
          for (const [groupe, modules] of Object.entries(GROUPES)) {
            if (modules.some((m) => id.includes(`/node_modules/${m}`))) return groupe;
          }
          return undefined;
        },
      },
    },
  },
});
