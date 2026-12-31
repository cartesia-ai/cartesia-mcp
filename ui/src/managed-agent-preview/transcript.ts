export type Role = "user" | "assistant";
export type ToolCall = {
  id?: string;
  name: string;
  type?: string;
  arguments?: Record<string, unknown> | null;
  result?: string | null;
  is_error?: boolean;
};
export type TurnEvent =
  | { type: "turn_output_text_delta"; turn: number; text: string }
  | {
      type: "turn_started" | "turn_ended";
      turn: number;
      role: Role;
      start_time: number;
      end_time?: number;
      eager_end_timestamp?: number;
      text?: string;
      interrupted?: boolean;
      ignored?: boolean;
      tool_calls?: ToolCall[];
    };
export type Turn = {
  id: number;
  role: Role;
  startTime: number;
  endTime: number | undefined;
  text: string;
  ended: boolean;
  interrupted: boolean;
  ignored: boolean;
  toolCalls: ToolCall[];
};

/**
 * Applies a transcript event to the turns. Turns overlap when the caller
 * interrupts, so they are ordered by start time rather than arrival.
 */
export function applyTurnEvent(turns: Turn[], event: TurnEvent): Turn[] {
  const existing = turns.find((turn) => turn.id === event.turn);
  if (event.type === "turn_output_text_delta") {
    if (!existing || existing.ended) return turns;
    return turns.map((turn) => {
      if (turn !== existing) return turn;
      return { ...turn, text: turn.text + event.text };
    });
  }
  if (event.type === "turn_started" && existing) return turns;
  const turn: Turn = {
    id: event.turn,
    role: event.role,
    startTime: event.start_time,
    endTime: event.eager_end_timestamp ?? event.end_time,
    text: event.text ?? "",
    ended: event.type === "turn_ended",
    interrupted: event.interrupted ?? false,
    ignored: event.ignored ?? false,
    // Starts and results arrive separately; only finished calls are shown.
    toolCalls: (event.tool_calls ?? []).filter((call) => call.result != null || call.is_error),
  };
  return [...turns.filter((other) => other !== existing), turn].sort(
    (a, b) => a.startTime - b.startTime,
  );
}

/** Closes the turns a hangup cut off, dropping any that said nothing. */
export function finishTurns(turns: Turn[]): Turn[] {
  return turns
    .filter((turn) => turn.ended || turn.text)
    .map((turn) => {
      if (turn.ended) return turn;
      return { ...turn, ended: true };
    });
}

/** Seconds the agent took to answer, or undefined unless it directly answers a user turn. */
export function responseLatency(turn: Turn, previous: Turn | undefined) {
  if (turn.role !== "assistant" || previous?.role !== "user") return undefined;
  // The user's turn is still open.
  if (previous.endTime === undefined) return undefined;
  const seconds = turn.startTime - previous.endTime;
  if (seconds >= 0) return seconds;
  return undefined;
}
