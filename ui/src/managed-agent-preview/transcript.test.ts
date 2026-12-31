import assert from "node:assert/strict";
import { test } from "node:test";

import {
  applyTurnEvent,
  finishTurns,
  type Role,
  responseLatency,
  type Turn,
  type TurnEvent,
} from "./transcript.ts";

const NO_TURNS: Turn[] = [];
const started = (turn: number, role: Role, start_time: number): TurnEvent => ({
  type: "turn_started",
  turn,
  role,
  start_time,
});
const delta = (turn: number, text: string): TurnEvent => ({ type: "turn_output_text_delta", turn, text });
const ended = (turn: number, role: Role, start_time: number, text: string) => ({
  type: "turn_ended" as const,
  turn,
  role,
  start_time,
  end_time: start_time + 1,
  text,
});
const read = (events: TurnEvent[]) =>
  events.reduce(applyTurnEvent, NO_TURNS).map((turn) => `${turn.role}: ${turn.text}`);

test("streams text, then keeps the final text", () => {
  const events = [started(1, "assistant", 0), delta(1, "Hello "), delta(1, "there")];
  assert.deepEqual(read(events), ["assistant: Hello there"]);
  assert.deepEqual(read([...events, ended(1, "assistant", 0, "Hello there."), delta(1, "late")]), [
    "assistant: Hello there.",
  ]);
});

test("orders overlapping turns by when they started", () => {
  assert.deepEqual(
    read([
      started(1, "assistant", 0),
      ended(3, "assistant", 4, "Sure."),
      ended(2, "user", 2, "Wait."),
      ended(1, "assistant", 0, "Hi, I'm"),
    ]),
    ["assistant: Hi, I'm", "user: Wait.", "assistant: Sure."],
  );
});

test("a hangup keeps what was said and drops turns with no words", () => {
  const events = [started(1, "assistant", 0), delta(1, "Let me"), started(2, "user", 1)];
  const turns = finishTurns(events.reduce(applyTurnEvent, NO_TURNS));
  assert.deepEqual(
    turns.map(({ text, ended }) => ({ text, ended })),
    [{ text: "Let me", ended: true }],
  );
});

test("times a reply from when the caller was heard to finish", () => {
  const latencyAfter = (user: TurnEvent) => {
    const events = [user, started(2, "assistant", 3)];
    const [previous, reply] = events.reduce(applyTurnEvent, NO_TURNS);
    assert.ok(reply);
    return responseLatency(reply, previous);
  };
  const user = ended(1, "user", 1, "Hi");
  assert.equal(latencyAfter(user), 1);
  assert.equal(latencyAfter({ ...user, eager_end_timestamp: 1.5 }), 1.5);
  assert.equal(latencyAfter(started(1, "user", 1)), undefined);
  assert.equal(latencyAfter(ended(1, "assistant", 1, "Hi")), undefined);
});
