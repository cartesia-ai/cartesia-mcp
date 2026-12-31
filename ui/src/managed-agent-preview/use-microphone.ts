import { useCallback, useEffect, useRef, useState } from "react";

const systemSettings = /mac/i.test(navigator.userAgent)
  ? "System Settings › Privacy & Security › Microphone"
  : "your computer's microphone settings";

/** What the microphone card says. It replaces the call card, except when "ready". */
const HELP = {
  ready: {},
  waiting: { help: "Allow microphone access to start talking.", button: "Waiting…" },
  blocked: { help: "Microphone access is unavailable in this chat." },
  denied: {
    help: "Microphone blocked. Open microphone permissions in your app or browser settings and allow access. Then ask to call again.",
  },
  dismissed: {
    help: "Microphone access wasn't allowed. Try again, or check your app or browser settings.",
    button: "Try again",
  },
  missing: { help: "Connect a microphone and try again.", button: "Check microphone" },
  system: { help: `Allow your browser in ${systemSettings}.`, button: "Check microphone" },
  busy: { help: "Close the app that's using it, then try again.", button: "Check microphone" },
  unavailable: { help: "Try again in a moment.", button: "Check microphone" },
} satisfies Record<string, { help?: string; button?: string }>;
type MicState = keyof typeof HELP;

/**
 * Whether the host never offers the microphone. A "denied" permission doesn't
 * count: Claude desktop reports it before anyone has asked.
 */
function hostBlocksMic() {
  // Only Chromium has this, and TypeScript doesn't know it.
  const { permissionsPolicy, featurePolicy } = document as {
    permissionsPolicy?: { allowsFeature(name: string): boolean };
    featurePolicy?: { allowsFeature(name: string): boolean };
  };
  const policy = permissionsPolicy ?? featurePolicy;
  return !navigator.mediaDevices?.getUserMedia || policy?.allowsFeature("microphone") === false;
}

function explain(error: unknown, permission: PermissionStatus | undefined): MicState {
  if (hostBlocksMic()) return "blocked";
  const { name = "", message = "" } = error instanceof Error ? error : {};
  switch (name) {
    case "NotAllowedError":
      if (/system/i.test(message)) return "system";
      return permission?.state === "denied" ? "denied" : "dismissed";
    case "NotFoundError":
    case "OverconstrainedError":
      return "missing";
    case "NotReadableError":
    case "AbortError":
      return "busy";
    default:
      return "unavailable";
  }
}

export function useMicrophone(inCall: boolean) {
  const [state, setState] = useState<MicState>(() => (hostBlocksMic() ? "blocked" : "ready"));
  const permission = useRef<PermissionStatus>(undefined);
  const inCallRef = useRef(inCall);
  useEffect(() => {
    inCallRef.current = inCall;
  }, [inCall]);

  // Keeps the card in step with the browser's microphone setting, except during a call.
  useEffect(() => {
    let closed = false;
    const update = () => {
      if (inCallRef.current || permission.current?.state === "denied") return;
      setState((current) => (current === "denied" || current === "dismissed" ? "ready" : current));
    };
    // Not every browser lets a page ask about the microphone.
    navigator.permissions?.query({ name: "microphone" as PermissionName }).then(
      (status) => {
        if (closed) return;
        permission.current = status;
        status.addEventListener("change", update);
      },
      () => {},
    );
    return () => {
      closed = true;
      permission.current?.removeEventListener("change", update);
    };
  }, []);

  const showError = useCallback(
    (error: unknown) => setState(explain(error, permission.current)),
    [],
  );

  /** Asks for the microphone if needed, and says whether it can be used. */
  const request = useCallback(async () => {
    if (hostBlocksMic()) {
      setState("blocked");
      return false;
    }
    if (permission.current?.state === "granted") return true;
    setState("waiting");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      for (const track of stream.getTracks()) track.stop();
      setState("ready");
      return true;
    } catch (error) {
      showError(error);
      return false;
    }
  }, [showError]);

  const { help, button }: { help?: string; button?: string } = HELP[state];
  return { state, help, button, request, showError };
}
