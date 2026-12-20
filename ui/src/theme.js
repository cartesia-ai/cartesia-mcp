import {
  applyDocumentTheme,
  applyHostFonts,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps/app-with-deps";

/**
 * Prefer the MCP host theme; otherwise follow the OS / browser preference.
 * @param {"light" | "dark" | undefined} hostTheme
 * @param {boolean} prefersDark
 * @returns {"light" | "dark"}
 */
export function resolveTheme(hostTheme, prefersDark) {
  if (hostTheme === "light" || hostTheme === "dark") return hostTheme;
  return prefersDark ? "dark" : "light";
}

/**
 * @returns {boolean}
 */
export function systemPrefersDark() {
  return globalThis.matchMedia?.("(prefers-color-scheme: dark)")?.matches === true;
}

/**
 * Apply host theme + optional host style variables / fonts.
 * Safe to call before connect (falls back to system preference).
 * @param {import("@modelcontextprotocol/ext-apps").McpUiHostContext | null | undefined} ctx
 * @param {{ prefersDark?: boolean }} [opts]
 * @returns {"light" | "dark"}
 */
export function applyThemeFromHostContext(ctx, opts = {}) {
  const prefersDark = opts.prefersDark ?? systemPrefersDark();
  const theme = resolveTheme(ctx?.theme, prefersDark);
  applyDocumentTheme(theme);
  if (ctx?.styles?.variables) {
    applyHostStyleVariables(ctx.styles.variables);
  }
  if (ctx?.styles?.css?.fonts) {
    applyHostFonts(ctx.styles.css.fonts);
  }
  return theme;
}
