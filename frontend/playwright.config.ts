import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  reporter: "list",
  outputDir: "/tmp/test-results",
  timeout: 30_000,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://ingress:8080",
    trace: "retain-on-failure",
    ...devices["Desktop Chrome"],
  },
});
