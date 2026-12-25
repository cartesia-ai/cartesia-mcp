import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// MCP Apps hosts load one HTML document, so everything is inlined into it.
// The single-file plugin needs one entry per build: `--mode` picks the app.
const ENTRIES = {
  production: "tts-player.html",
  "voice-preview": "voice-preview.html",
};

export default defineConfig(({ mode }) => ({
  plugins: [viteSingleFile()],
  build: {
    outDir: "../cartesia_mcp/static",
    emptyOutDir: false,
    rollupOptions: { input: ENTRIES[mode] ?? ENTRIES.production },
  },
}));
