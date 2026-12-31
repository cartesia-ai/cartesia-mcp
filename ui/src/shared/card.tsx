import "./theme.css";

import type { App } from "@modelcontextprotocol/ext-apps";
import { useApp } from "@modelcontextprotocol/ext-apps/react";
import { type ComponentType, StrictMode, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

import { useHostTheme } from "./theme.ts";
import type { ToolResult } from "./tool-result.ts";

export type Card = {
  /** The connection to the chat app, or null until it is ready. */
  app: App | null;
  /** The latest result of the tool that opened this card. */
  result: ToolResult | undefined;
  /** Why there will be no result, if the call was cancelled or the connection failed. */
  failure: string | undefined;
};

/** Connects to the chat app. `onClose` runs when it is about to remove the card. */
export function useCard(name: string, onClose?: () => void): Card {
  const [result, setResult] = useState<ToolResult>();
  const [cancelled, setCancelled] = useState(false);
  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });

  const { app, error } = useApp({
    appInfo: { name, version: "1.0.0" },
    capabilities: {},
    // Handlers go here because the host sends the result as soon as it connects.
    onAppCreated(created) {
      created.addEventListener("toolresult", (next) => setResult(next as ToolResult));
      created.addEventListener("toolcancelled", () => setCancelled(true));
      created.onteardown = async () => {
        close.current?.();
        return {};
      };
    },
  });
  useHostTheme(app);

  let failure: string | undefined;
  if (error) failure = "Couldn’t connect to this chat app.";
  else if (cancelled && !result) failure = "The request was cancelled.";
  return { app, result, failure };
}

export function renderCard(Component: ComponentType) {
  const root = document.getElementById("root");
  if (!root) throw new Error("Missing #root");
  createRoot(root).render(
    <StrictMode>
      <Component />
    </StrictMode>,
  );
}
