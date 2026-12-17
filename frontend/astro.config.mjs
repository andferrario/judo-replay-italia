// @ts-check
import { defineConfig } from "astro/config";

// A static site for GitHub Pages; pages link to each other and to assets/ with relative paths.
export default defineConfig({
  site: "https://andferrario.github.io",
  base: "/judo-replay-italia",
  outDir: process.env.OUT_DIR ?? "dist",
  compressHTML: false,
  build: { format: "directory" },
});
