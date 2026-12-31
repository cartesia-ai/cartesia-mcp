import type { App } from "@modelcontextprotocol/ext-apps";
import clsx from "clsx";
import {
  ExternalLink,
  Headphones,
  type LucideIcon,
  Mic,
  MicOff,
  PhoneOff,
} from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";

import { Button } from "../shared/button.tsx";
import { useCard } from "../shared/card.tsx";
import { copyText, useOutcome } from "../shared/clipboard.ts";
import { errorText, isRecord, type ToolResult } from "../shared/tool-result.ts";
import { CallTranscript } from "./call-transcript.tsx";
import { drawOrb } from "./orb.ts";
import { useCall } from "./use-call.ts";
import { useMicrophone } from "./use-microphone.ts";

type Preview = {
  agentId: string;
  agentName: string;
  playgroundUrl: string;
  configOverrides?: unknown;
  dynamicVariables?: unknown;
};

function readPreview(result: ToolResult | undefined) {
  if (!result || result.isError || !isRecord(result.structuredContent)) return undefined;
  return { ...result.structuredContent, ...result._meta } as Preview;
}

/** What an API error means to the user, or nothing if it isn't about their agent or key. */
function describeApiError(text: string) {
  const error = JSON.parse(text.match(/\{"status".*\}/s)?.[0] ?? "{}");
  if (error.status === 401) {
    return "Your Cartesia API key isn’t valid. Update it in your app’s MCP settings.";
  }
  // Errors without a title are worded for the coding agent.
  if (error.title) return error.message ?? error.title;
  return "";
}

/** Asks our server for the URL of a new call. */
async function createSession(app: App, preview: Preview): Promise<string> {
  const request = app.callServerTool(
    {
      name: "preview_agent",
      arguments: {
        agent_id: preview.agentId,
        config_overrides: preview.configOverrides,
        dynamic_variables: preview.dynamicVariables,
        start_call: true,
      },
    },
    // The host may ask the user to approve this first.
    { timeout: 300_000 },
  );
  const result = (await request.catch(() => ({ isError: true }))) as ToolResult;
  if (result.isError) throw new Error(describeApiError(errorText(result, "")));
  const session = result._meta?.session;
  if (!isRecord(session) || typeof session.url !== "string") throw new Error();
  return session.url;
}

function Orb({
  agentId,
  getOutput,
}: {
  agentId: string;
  getOutput: () => AnalyserNode | undefined;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    if (canvas.current) return drawOrb(canvas.current, agentId, getOutput);
  }, [agentId, getOutput]);
  return <canvas ref={canvas} aria-hidden="true" className="size-8 shrink-0" />;
}

type HeaderProps = { icon: ReactNode; title: string; detail: ReactNode; children?: ReactNode };

function Header({ icon, title, detail, children }: HeaderProps) {
  return (
    <header className="flex min-h-16 flex-wrap items-center justify-between gap-x-3 gap-y-2 px-4 py-3">
      <div className="flex min-w-0 flex-1 basis-40 items-center gap-2.5">
        {icon}
        <div className="min-w-0">
          <h1 title={title} className="truncate font-medium">
            {title}
          </h1>
          <div className="text-xs text-muted-foreground">{detail}</div>
        </div>
      </div>
      {children}
    </header>
  );
}

type RoundButtonProps = {
  icon: LucideIcon;
  label: string;
  caption: string;
  pressed?: boolean;
  danger?: boolean;
  onClick: () => void;
};

function RoundButton({ icon: Icon, label, caption, pressed, danger, onClick }: RoundButtonProps) {
  return (
    <span className="flex flex-col items-center gap-1.5">
      <button
        type="button"
        aria-label={label}
        aria-pressed={pressed}
        onClick={onClick}
        className={clsx(
          "grid size-12 place-items-center rounded-full transition-colors [&_svg]:size-5",
          danger
            ? "bg-destructive/10 text-destructive-text hover:bg-destructive/20"
            : "bg-muted hover:bg-field-hover",
          pressed && "text-destructive",
        )}
      >
        <Icon aria-hidden="true" />
      </button>
      <span aria-hidden="true" className="text-xs text-muted-foreground">
        {caption}
      </span>
    </span>
  );
}

function PlaygroundLinks({ app, url }: { app: App; url: string }) {
  const [copied, reportCopy] = useOutcome();
  const [opening, setOpening] = useState(false);
  const [openFailed, setOpenFailed] = useState(false);
  let copyLabel = "Copy link";
  if (copied === "done") copyLabel = "Copied";
  if (copied === "failed") copyLabel = "Couldn’t copy";

  async function open() {
    setOpening(true);
    setOpenFailed(false);
    const result = await app.openLink({ url }).catch(() => ({ isError: true }));
    setOpenFailed(Boolean(result.isError));
    setOpening(false);
  }

  return (
    <div className="mt-2">
      <div className="flex flex-wrap gap-1">
        <Button variant="outline" size="sm" disabled={opening} onClick={open}>
          Open in Playground
          <ExternalLink aria-hidden="true" className="size-3.5" />
        </Button>
        <Button variant="ghost" size="sm" onClick={async () => reportCopy(await copyText(url))}>
          <span role="status">{copyLabel}</span>
        </Button>
      </div>
      {openFailed && (
        <p role="status" className="mt-1.5 text-xs text-muted-foreground">
          Couldn’t open Playground. Copy the link to open it in your browser.
        </p>
      )}
    </div>
  );
}

function CallCard({ app, preview }: { app: App; preview: Preview }) {
  const showMicError = useRef<(error: unknown) => void>(undefined);
  const call = useCall({
    createSession: () => createSession(app, preview),
    onMicError: (error) => showMicError.current?.(error),
  });
  const mic = useMicrophone(call.inCall);
  useEffect(() => {
    showMicError.current = mic.showError;
  }, [mic.showError]);

  const previewButton = useRef<HTMLButtonElement>(null);
  const [regainFocus, setRegainFocus] = useState(false);
  // The button only exists again once the microphone card is gone.
  useEffect(() => {
    if (!regainFocus || mic.state !== "ready") return;
    previewButton.current?.focus({ preventScroll: true });
    setRegainFocus(false);
  }, [regainFocus, mic.state]);

  const startButton = (
    <Button
      ref={previewButton}
      title="Talks in your browser, using your microphone"
      onClick={async ({ detail: clickCount }) => {
        // Double-clicking End would land its second click here and start a new call.
        if (clickCount > 1) return;
        if (await mic.request()) call.start();
      }}
    >
      <Headphones aria-hidden="true" className="size-4" />
      Preview
    </Button>
  );
  const isIdle = call.status === "Idle";
  const needsMic = mic.state !== "ready";

  return (
    <main className="max-w-[420px] p-0.5">
      {needsMic && (
        <section
          aria-label="Microphone access"
          className="overflow-clip rounded-xl border border-control-border bg-card"
        >
          <Header
            icon={
              <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-muted">
                <Mic aria-hidden="true" className="size-4" />
              </span>
            }
            title={preview.agentName}
            detail={<p role="status">{mic.help}</p>}
          >
            {mic.button && (
              <Button
                disabled={mic.state === "waiting"}
                onClick={async () => setRegainFocus(await mic.request())}
              >
                {mic.button}
              </Button>
            )}
          </Header>
        </section>
      )}
      {/* Hidden rather than removed, which keeps the orb and transcript. */}
      <section
        aria-label="Call"
        hidden={needsMic}
        className="overflow-clip rounded-xl border border-control-border bg-card"
      >
        <Header
          icon={<Orb agentId={preview.agentId} getOutput={call.getOutput} />}
          title={preview.agentName}
          detail={
            isIdle ? (
              "Agent preview"
            ) : (
              <>
                <span role="status">{call.status}</span>
                <span className="tabular-nums"> · {call.elapsed}</span>
              </>
            )
          }
        >
          {isIdle && startButton}
        </Header>
        {!isIdle && (
          <>
            <CallTranscript
              calls={call.calls}
              agentName={preview.agentName}
              readVoice={call.readVoice}
            />
            {/* A fixed height, so the card doesn't move when a call ends. */}
            <footer className="flex h-24 items-center justify-center gap-7 border-t border-boundary">
              {call.inCall ? (
                <>
                  <RoundButton
                    icon={call.muted ? MicOff : Mic}
                    label={call.muted ? "Unmute" : "Mute"}
                    caption={call.muted ? "Unmute" : "Mute"}
                    pressed={call.muted}
                    onClick={call.toggleMute}
                  />
                  <RoundButton
                    icon={PhoneOff}
                    label="End call"
                    caption="End"
                    danger
                    onClick={call.end}
                  />
                </>
              ) : (
                startButton
              )}
            </footer>
          </>
        )}
      </section>
      {call.problem && (
        <p role="alert" className="mt-2 text-destructive-text">
          {call.problem}
        </p>
      )}
      <PlaygroundLinks app={app} url={preview.playgroundUrl} />
    </main>
  );
}

export function AgentPreview() {
  // Removing the card ends the call, because `useCall` ends it on `pagehide`.
  const { app, result, failure } = useCard("Cartesia Managed Agent preview", () =>
    window.dispatchEvent(new Event("pagehide")),
  );
  const preview = readPreview(result);
  if (app && preview) return <CallCard app={app} preview={preview} />;
  if (result || failure) {
    return (
      <p role="alert" className="p-4">
        {failure ?? "Couldn’t load the agent preview."}
      </p>
    );
  }
  return (
    <p role="status" className="p-4 text-muted-foreground">
      Loading preview…
    </p>
  );
}
