import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  use: {
    baseURL: process.env.LIVELENS_TEST_URL || "http://127.0.0.1:8085",
    reducedMotion: "reduce",
  },
  workers: 1,
});
