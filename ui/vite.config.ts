import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { viteSingleFile } from "vite-plugin-singlefile";

// MCP Apps hosts load one HTML document, so everything is inlined into it.
// Each app is its own build: `--mode <app>` builds <app>.html.
export default defineConfig(({ command, mode }) => ({
  plugins: [react(), tailwindcss(), command === "build" && viteSingleFile()],
  // `--mode` names an app here, so React needs to be told this is production.
  define: command === "build" ? { "process.env.NODE_ENV": '"production"' } : {},
  build: {
    outDir: "../cartesia_mcp/static",
    emptyOutDir: false,
    rollupOptions: { input: `${mode}.html` },
  },
}));
