import assert from "node:assert/strict";
import { test } from "node:test";

import {
  activeWordIndex,
  alignTimings,
  localeFlag,
  localeLabel,
  proportionalTimings,
  shareUrl,
  timedTokens,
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

test("share links open the Playground on the same line", () => {
  const id = "db6b0ed5-d5d3-463d-ae85-518a07d3c2b4";
  const url = new URL(shareUrl(id, " I have an opening on Thursday at 2:30 PM, or Friday? "));
  assert.equal(url.origin + url.pathname, `https://play.cartesia.ai/voices/${id}`);
  assert.equal(url.searchParams.get("q"), id);
  assert.equal(url.searchParams.get("preview_text"), "I have an opening on Thursday at 2:30 PM, or Friday?");
  assert.match(url.search, /preview_text=I\+have\+an/);
  assert.equal(shareUrl(id, ""), `https://play.cartesia.ai/voices/${id}?q=${id}`);
});

// Timestamps as the live API returned them for Skylar.
const per = (chars, step = 0.1) => [...chars].map((c, i) => ({ word: c, start: i * step, end: (i + 1) * step }));
const words = (tokens) => tokens.filter((t) => t.isWord).map((t) => t.text);

test("Japanese and Chinese get words, timed from per-character stamps", () => {
  const ja = "こんにちは、スカイラーです。";
  const { tokens, exact } = timedTokens(ja, per(ja), 2, "ja");
  assert.equal(exact, true);
  assert.ok(words(tokens).length >= 3, words(tokens).join("|"));
  assert.ok(!words(tokens).includes(ja), "whole sentence must not be one word");
  const first = tokens.find((t) => t.isWord);
  assert.equal(first.text, "こんにちは");
  assert.equal(first.start, 0);
  assert.equal(first.end, 0.5);

  const zh = "你好，我是斯凯勒。";
  const zhWords = words(timedTokens(zh, per(zh), 1, "zh").tokens);
  assert.ok(zhWords.includes("你好"), zhWords.join("|"));
});

test("Thai combining marks stay inside their word", () => {
  const th = "สวัสดีค่ะ ฉันชื่อสกายลาร์";
  const { tokens } = timedTokens(th, per(th, 0.05), 2, "th");
  for (const w of words(tokens)) {
    assert.ok(!/^\p{M}/u.test(w), `word starts with a combining mark: ${w}`);
  }
  assert.ok(words(tokens).length >= 3, words(tokens).join("|"));
});

test("RTL and spaced scripts keep the API's word timing", () => {
  const he = "שלום, אני סקיילר.";
  const stamps = [
    { word: "שלום,", start: 0.04, end: 0.5 },
    { word: "אני", start: 0.6, end: 0.8 },
    { word: "סקיילר.", start: 0.9, end: 1.5 },
  ];
  const { tokens, exact } = timedTokens(he, stamps, 2, "he");
  assert.equal(exact, true);
  assert.deepEqual(
    tokens.filter((t) => t.isWord).map((t) => [t.text, t.start, t.end]),
    [
      ["שלום", 0.04, 0.5],
      ["אני", 0.6, 0.8],
      ["סקיילר", 0.9, 1.5],
    ],
  );
  // Punctuation and spaces stay as plain text, in order.
  assert.equal(tokens.map((t) => t.text).join(""), he);
});

test("no stamps: words are estimated across the clip", () => {
  const { tokens, exact } = timedTokens("one two", [], 2, "en");
  assert.equal(exact, false);
  const timed = tokens.filter((t) => t.isWord);
  assert.equal(timed[0].start, 0);
  assert.equal(timed.at(-1).end, 2);
});
