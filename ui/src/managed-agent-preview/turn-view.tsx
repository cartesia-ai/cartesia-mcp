import clsx from "clsx";
import { Check, ChevronDown, CircleAlert } from "lucide-react";
import { memo } from "react";

import { formatTime } from "../shared/audio.ts";
import type { Role, ToolCall, Turn } from "./transcript.ts";
import { VoiceBars } from "./voice-bars.tsx";

const TOOL_TYPES: Record<string, string> = {
  system: "System tool",
  webhook: "Webhook tool",
  client: "Client tool",
};

function formatArguments(args: ToolCall["arguments"]) {
  const lines = Object.entries(args ?? {}).map(
    ([name, value]) => `${name}: ${typeof value === "string" ? value : JSON.stringify(value)}`,
  );
  return lines.join("\n") || "Nothing";
}

function ToolCallView({ call }: { call: ToolCall }) {
  const type = TOOL_TYPES[call.type ?? ""];
  const Icon = call.is_error ? CircleAlert : Check;
  const label = "text-muted-foreground";
  const value = "max-h-64 overflow-auto font-mono wrap-break-word whitespace-pre-wrap";
  return (
    <details className="group col-span-full text-xs">
      <summary className="inline-flex h-7 max-w-full items-center gap-1.5 rounded-full border border-boundary bg-card pr-2.5 pl-2 text-muted-foreground transition-colors select-none hover:bg-field-hover">
        <Icon
          aria-hidden="true"
          className={clsx(
            "size-3.5 shrink-0",
            call.is_error ? "text-destructive" : "text-success",
          )}
        />
        <span className="truncate font-mono">{call.name}</span>
        {call.is_error && <span className="sr-only">, failed</span>}
        <ChevronDown
          aria-hidden="true"
          className="size-3 shrink-0 transition-transform group-open:rotate-180"
        />
      </summary>
      <dl className="mt-1.5 grid w-fit max-w-[80%] grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1.5 rounded-xl border border-boundary bg-card px-3.5 py-2.5">
        {/* Not every agent reports a tool's type. */}
        {type && (
          <>
            <dt className={label}>Type</dt>
            <dd>{type}</dd>
          </>
        )}
        <dt className={label}>Sent</dt>
        <dd className={value}>{formatArguments(call.arguments)}</dd>
        <dt className={label}>{call.is_error ? "Failed with" : "Got back"}</dt>
        <dd className={value}>{call.result || (call.is_error ? "No details" : "")}</dd>
      </dl>
    </details>
  );
}

function latencyColor(seconds: number) {
  if (seconds < 1.2) return "bg-success";
  if (seconds < 1.5) return "bg-warning";
  return "bg-destructive";
}

function Dots() {
  return (
    <span className="inline-flex items-center gap-1 py-1">
      {[0, 120, 240].map((delay) => (
        <span
          key={delay}
          className="size-1.5 animate-bounce rounded-full bg-current opacity-60"
          style={{ animationDelay: `${delay}ms` }}
        />
      ))}
    </span>
  );
}

type TurnViewProps = {
  turn: Turn;
  agentName: string;
  /** Seconds the agent took to answer, when this turn is an answer. */
  latency: number | undefined;
  readVoice: (role: Role) => number;
};

export const TurnView = memo(function TurnView({
  turn,
  agentName,
  latency,
  readVoice,
}: TurnViewProps) {
  const isUser = turn.role === "user";
  const isWaiting = !turn.ended && !turn.text;
  // A turn that only called a tool says nothing.
  const isSilent = turn.ended && !turn.text.trim();
  const speaker = isUser ? "You" : "Agent";
  const aside = turn.ignored ? ", ignored during introduction" : "";
  return (
    <div className="flex shrink-0 flex-col gap-1">
      <div
        aria-hidden="true"
        className={clsx(
          "flex items-center gap-1.5 text-xs text-muted-foreground",
          isUser && "justify-end",
        )}
      >
        <span className="truncate">{isUser ? "You" : agentName}</span>
        <VoiceBars leaving={turn.ended} isUser={isUser} readLevel={() => readVoice(turn.role)} />
        <span className="flex items-center gap-1.5 whitespace-nowrap tabular-nums opacity-75">
          {formatTime(turn.startTime)}
          {latency !== undefined && (
            <>
              <span className={`size-1 rounded-full ${latencyColor(latency)}`} />
              {latency.toFixed(1)}s
            </>
          )}
          {turn.interrupted && "· Interrupted"}
          {turn.ignored && "· Ignored during introduction"}
        </span>
      </div>
      {!isSilent && (
        <div
          aria-hidden="true"
          className={clsx(
            "max-w-[80%] rounded-[20px] px-4 py-2",
            isUser ? "self-end bg-user-bubble" : "self-start bg-muted",
          )}
        >
          {isWaiting ? (
            <Dots />
          ) : (
            <p dir="auto" className="wrap-break-word whitespace-pre-wrap">
              {turn.text}
              {!turn.ended && (
                <span className="ml-0.5 inline-block h-[1em] w-0.5 translate-y-[0.15em] animate-pulse bg-current" />
              )}
            </p>
          )}
        </div>
      )}
      {/* Screen readers get the finished turn, not each word as it streams. */}
      <span className="sr-only">
        {turn.ended && !isSilent && `${speaker}${aside}: ${turn.text}`}
      </span>
      {turn.toolCalls.map((call, i) => (
        <ToolCallView key={call.id ?? i} call={call} />
      ))}
    </div>
  );
});
