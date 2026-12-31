import assert from "node:assert/strict";
import { test } from "node:test";

import { localeFlag, localeLabel, shareUrl, voiceAccents } from "./voice.ts";

test("locales show their accent and flag", () => {
  assert.equal(localeLabel("en-GB"), "British English");
  assert.equal(localeLabel("not a locale"), "not a locale");
  assert.equal(localeFlag("en-GB"), "🇬🇧");
  assert.equal(localeFlag("ja"), "🇯🇵");
  assert.equal(localeFlag("xx"), "");
  assert.equal(localeFlag("not a locale"), "");
});

test("voice accents are native first, with one for each locale", () => {
  const accents = [
    { locale: "es-MX", accent: "mexican" },
    { locale: "en-US", accent: "general-american", is_native: true },
    { locale: "en-US", accent: "southern-us" },
  ];
  assert.deepEqual(voiceAccents({ language: "en", locales: [], accents }), [
    { locale: "en-US", accent: "general-american" },
    { locale: "es-MX", accent: "mexican" },
  ]);
  assert.deepEqual(voiceAccents({ language: "en", country: "GB" }), [{ locale: "en-GB" }]);
});

test("share links open the Playground on the same line", () => {
  assert.equal(
    shareUrl("voice_1", " Friday at 2:30 PM? "),
    "https://play.cartesia.ai/voices/voice_1?q=voice_1&preview_text=Friday+at+2%3A30+PM%3F",
  );
  assert.equal(shareUrl("voice_1", ""), "https://play.cartesia.ai/voices/voice_1?q=voice_1");
});
