import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// MCP Apps hosts load one HTML document, so everything is inlined into it.
// Each app is its own build: `--mode <app>` builds <app>.html.
export default defineConfig(({ mode }) => ({
  plugins: [viteSingleFile()],
  build: {
    outDir: "../cartesia_mcp/static",
    emptyOutDir: false,
    rollupOptions: { input: `${mode}.html` },
  },
}));
