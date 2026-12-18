import { defineConfig } from "@playwright/test";
// E2E uses SYNTHETIC data and a throwaway data dir. Start order: backend (127.0.0.1:8000) then Vite (127.0.0.1:5173).
export default defineConfig({
  testDir: "./e2e", timeout: 30_000, retries: 0, use: { baseURL: "http://127.0.0.1:5173", trace: "retain-on-failure" },
  webServer: [
    { command: "python run.py", cwd: "../backend", url: "http://127.0.0.1:8000/api/health", reuseExistingServer: false,
      env: { FINANCE_DATA_DIR: "./.e2e-data", FINANCE_DATABASE_URL: "sqlite:///./.e2e-data/e2e.db" } },
    { command: "npm run dev", url: "http://127.0.0.1:5173", reuseExistingServer: true },
  ],
});
