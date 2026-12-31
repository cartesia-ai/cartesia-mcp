import { useCallback, useEffect, useRef, useState } from "react";

import { formatTime } from "../shared/audio.ts";
import { type AgentCall, startAgentCall } from "./agent-call.ts";
import { readLevel } from "./orb.ts";
import { applyTurnEvent, finishTurns, type Role, type Turn } from "./transcript.ts";

const TICK_MS = 50;
/** Keeps "Speaking" through the natural gaps in speech. */
const SPEAKING_HOLD_MS = 400;

/** One call's transcript. `length` is set once a call that connected has ended. */
export type CallRecord = { id: number; turns: Turn[]; ended: boolean; length?: string };
export type CallStatus =
  | "Idle"
  | "Connecting"
  | "Connected"
  | "Listening"
  | "Speaking"
  | "Call ended";

type UseCallOptions = {
  createSession: () => Promise<string>;
  onMicError: (error: unknown) => void;
};

/** Runs one call at a time, keeping the transcripts of earlier ones. */
export function useCall({ createSession, onMicError }: UseCallOptions) {
  const live = useRef<AgentCall>(undefined);
  const agentLevel = useRef(0);
  const [calls, setCalls] = useState<CallRecord[]>([]);
  const [status, setStatus] = useState<CallStatus>("Idle");
  const [elapsed, setElapsed] = useState("0:00");
  const [muted, setMuted] = useState(false);
  const [problem, setProblem] = useState<string>();

  const end = useCallback(() => live.current?.end(), []);
  useEffect(() => {
    window.addEventListener("pagehide", end);
    return () => {
      window.removeEventListener("pagehide", end);
      end();
    };
  }, [end]);

  function start() {
    if (live.current) return;
    const id = Date.now();
    const startedAt = Date.now();
    const lastElapsed = elapsed;
    const hadCall = calls.length > 0;
    let connection: CallStatus = "Connecting";
    let isReady = false;
    let turns: Turn[] = [];
    let audibleUntil = 0;

    const update = (next: Partial<CallRecord>) =>
      setCalls((all) => all.map((call) => (call.id === id ? { ...call, ...next } : call)));
    const readElapsed = () => formatTime((Date.now() - startedAt) / 1000);

    function readStatus(): CallStatus {
      if (!isReady) return connection;
      const isSpeaking = (role: Role) => turns.some((turn) => !turn.ended && turn.role === role);
      // Both speak at once during an interruption; the caller is the one being heard.
      if (isSpeaking("user")) return "Listening";
      if (isSpeaking("assistant") || performance.now() < audibleUntil) return "Speaking";
      return "Listening";
    }

    function tick() {
      if (!live.current) return;
      agentLevel.current += (readLevel(live.current.output) - agentLevel.current) * 0.3;
      if (agentLevel.current > 0.01) audibleUntil = performance.now() + SPEAKING_HOLD_MS;
      setStatus(readStatus());
      setElapsed(readElapsed());
    }

    function close() {
      clearInterval(ticker);
      live.current = undefined;
      agentLevel.current = 0;
    }

    live.current = startAgentCall({
      createSession,
      onOpen() {
        connection = "Connected";
      },
      onReady() {
        isReady = true;
      },
      onTurnEvent(event) {
        turns = applyTurnEvent(turns, event);
        update({ turns });
      },
      onMicError(error) {
        close();
        setCalls((all) => all.filter((call) => call.id !== id));
        setStatus(hadCall ? "Call ended" : "Idle");
        setElapsed(lastElapsed);
        onMicError(error);
      },
      onEnd(error) {
        close();
        const length = readElapsed();
        turns = finishTurns(turns);
        update({ turns, ended: true, length: isReady ? length : undefined });
        setStatus("Call ended");
        setElapsed(length);
        if (!error) return;
        const what = isReady ? "The call was cut off." : "Couldn’t connect to the agent.";
        setProblem(`${what} ${error.message}`.trim());
      },
    });
    const ticker = setInterval(tick, TICK_MS);
    setCalls((all) => [...all, { id, turns: [], ended: false }]);
    setStatus(connection);
    setElapsed("0:00");
    setMuted(false);
    setProblem(undefined);
  }

  function toggleMute() {
    live.current?.setMuted(!muted);
    setMuted(!muted);
  }

  /** How loud each side is right now. */
  const readVoice = useCallback(
    (role: Role) => (role === "user" ? (live.current?.getMicLevel() ?? 0) : agentLevel.current),
    [],
  );
  /** The audio the agent is playing, or undefined between calls. */
  const getOutput = useCallback(() => live.current?.output, []);

  const inCall = status !== "Idle" && status !== "Call ended";
  return {
    calls,
    status,
    elapsed,
    inCall,
    muted,
    problem,
    start,
    end,
    toggleMute,
    readVoice,
    getOutput,
  };
}
