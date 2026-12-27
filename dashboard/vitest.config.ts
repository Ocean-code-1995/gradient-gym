import { defineConfig } from "vitest/config";

// Tests import the same YAML presets as the Python CLI, outside the Vite app.
export default defineConfig({
  server: { fs: { allow: [".", "../configs/experiments"] } },
});
