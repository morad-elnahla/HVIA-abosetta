import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  workers: 1,
  retries: 0,
  timeout: 45000,
  use: {
    baseURL: "http://127.0.0.1:" + (Number(process.env.ABO_TEST_PORT) || 8000),
    channel: "chrome",
    viewport: { width: 1440, height: 960 },
    locale: "ar-EG",
    reducedMotion: "reduce",
    trace: "off",
  },
  reporter: "line",
});
