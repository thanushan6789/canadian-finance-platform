import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
// Dev server proxies /api to the local backend, so cookies stay same-origin (127.0.0.1 only).
export default defineConfig({ plugins: [react()], server: { host: "127.0.0.1", port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } } });
