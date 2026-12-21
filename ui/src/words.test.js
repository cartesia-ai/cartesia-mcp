import assert from "node:assert/strict";
import { test } from "node:test";

import {
  activeWordIndex,
  alignTimings,
  localeFlag,
  localeLabel,
  proportionalTimings,
  titleCase,
  tokenize,
  voiceLocales,
} from "./words.js";

test("tokenize keeps whitespace between words", () => {
  const tokens = tokenize("Hi  there,\nfriend");
  assert.deepEqual(
    tokens.map((t) => t.text),
    ["Hi", "  ", "there,", "\n", "friend"],
  );
  assert.deepEqual(
    tokens.filter((t) => t.isWord).map((t) => t.text),
    ["Hi", "there,", "friend"],
  );
});

test("proportional timings fill the clip in order", () => {
  const timings = proportionalTimings(["a", "longer"], 9);
  assert.equal(timings[0].start, 0);
  assert.equal(timings.at(-1).end, 9);
  // "a" weighs 2, "longer" weighs 7.
  assert.equal(timings[0].end, 2);
  assert.deepEqual(proportionalTimings(["a"], 0), []);
});

test("exact stamps are used when counts match", () => {
  const { timings, exact } = alignTimings(
    ["Hello,", "world."],
    [
      { word: "Hello,", start: 0.1, end: 0.4 },
      { word: "world.", start: 0.5, end: 0.9 },
    ],
    1,
  );
  assert.equal(exact, true);
  assert.deepEqual(timings[1], { word: "world.", start: 0.5, end: 0.9 });
});

test("split stamps merge back into one transcript word", () => {
  const { timings, exact } = alignTimings(
    ["e-mail", "me"],
    [
      { word: "e", start: 0, end: 0.1 },
      { word: "mail", start: 0.1, end: 0.4 },
      { word: "me", start: 0.5, end: 0.7 },
    ],
    1,
  );
  assert.equal(exact, true);
  assert.deepEqual(timings[0], { word: "e-mail", start: 0, end: 0.4 });
  assert.deepEqual(timings[1], { word: "me", start: 0.5, end: 0.7 });
});

test("missing stamps fall back to the estimate", () => {
  const { exact, timings } = alignTimings(["one", "two"], [], 2);
  assert.equal(exact, false);
  assert.equal(timings.length, 2);
});

test("active word follows playback and holds through gaps", () => {
  const timings = [
    { word: "a", start: 0.2, end: 0.4 },
    { word: "b", start: 0.6, end: 0.8 },
  ];
  assert.equal(activeWordIndex(timings, 0.1), -1);
  assert.equal(activeWordIndex(timings, 0.3), 0);
  assert.equal(activeWordIndex(timings, 0.5), 0);
  assert.equal(activeWordIndex(timings, 2), 1);
});

test("labels", () => {
  assert.equal(localeLabel("en-US"), "English (American)");
  assert.equal(localeLabel("en_GB"), "English (British)");
  assert.equal(localeLabel("de"), "German");
  assert.equal(localeLabel("de-DE"), "German");
  assert.equal(localeLabel("hi-IN"), "Hindi");
  assert.equal(localeLabel("es-MX"), "Spanish (Mexican)");
  assert.equal(localeLabel("fr-CA"), "French (Canadian)");
});

test("flags, ids and attribute text", () => {
  assert.equal(localeFlag("en-US"), "🇺🇸");
  assert.equal(localeFlag("en_GB"), "🇬🇧");
  assert.equal(localeFlag("ja"), "🇯🇵");
  assert.equal(localeFlag("xx"), "");
  assert.equal(titleCase("young_adult"), "Young Adult");
  assert.equal(titleCase("Customer Service"), "Customer Service");
});

test("voice locales come from accents, native first", () => {
  const voice = {
    language: "en",
    country: "US",
    locales: [],
    accents: [
      { accent: "mexican", locale: "es-MX", is_native: false },
      { accent: "general-american", locale: "en-US", is_native: true },
    ],
  };
  assert.deepEqual(voiceLocales(voice), ["en-US", "es-MX"]);
  assert.deepEqual(voiceLocales({ language: "en", country: "GB", locales: [] }), ["en-GB"]);
  assert.deepEqual(voiceLocales({ language: "fr" }), ["fr"]);
});
