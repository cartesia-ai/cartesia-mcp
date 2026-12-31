import assert from "node:assert/strict";
import test from "node:test";

import { readData } from "./tool-result.ts";

test("reads the same data from every shape a host can pass on", () => {
  const voice = { id: "voice_1", name: "Ada" };
  assert.deepEqual(readData({ structuredContent: voice }), voice);
  assert.deepEqual(readData({ structuredContent: { result: voice } }), voice);
  assert.deepEqual(readData({ content: [{ type: "text", text: JSON.stringify(voice) }] }), voice);
  assert.equal(readData({ content: [{ type: "text", text: "Not JSON" }] }), undefined);
});
