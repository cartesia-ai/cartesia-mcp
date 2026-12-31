import type { App } from "@modelcontextprotocol/ext-apps";
import { applyDocumentTheme, applyHostFonts } from "@modelcontextprotocol/ext-apps";
import { useLayoutEffect } from "react";

const SIDES = ["top", "right", "bottom", "left"] as const;

/**
 * Follows the host's light or dark theme, font and safe area. The colors stay
 * Cartesia's, so the host's color variables are deliberately not applied.
 */
export function useHostTheme(app: App | null) {
  useLayoutEffect(() => {
    const system = matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      // Change notifications can omit fields, so read the merged context.
      const context = app?.getHostContext();
      applyDocumentTheme(context?.theme ?? (system.matches ? "dark" : "light"));

      const { css, variables } = context?.styles ?? {};
      if (css?.fonts) applyHostFonts(css.fonts);
      const font = variables?.["--font-sans"];
      if (font) document.documentElement.style.setProperty("--font-sans", font);

      const insets = context?.safeAreaInsets;
      for (const side of SIDES) {
        document.body.style.setProperty(`padding-${side}`, `${insets?.[side] ?? 0}px`);
      }
    };
    apply();
    app?.addEventListener("hostcontextchanged", apply);
    system.addEventListener("change", apply);
    return () => {
      app?.removeEventListener("hostcontextchanged", apply);
      system.removeEventListener("change", apply);
    };
  }, [app]);
}
