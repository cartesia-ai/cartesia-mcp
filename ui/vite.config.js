import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// MCP Apps hosts load one HTML document, so everything is inlined into it.
// Each app is its own build: `--mode draft-preview` builds draft-preview.html.
export default defineConfig(({ mode }) => {
  let input = "tts-player.html";
  if (mode === "draft-preview") input = "draft-preview.html";
  return {
    plugins: [viteSingleFile()],
    build: {
      outDir: "../cartesia_mcp/static",
      emptyOutDir: false,
      rollupOptions: { input },
    },
  };
});
