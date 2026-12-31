import assert from "node:assert/strict";
import { test } from "node:test";

import { localeFlag, localeLabel, shareUrl, voiceLocales } from "./voice.ts";

test("locale labels name the accent only when it matters", () => {
  assert.equal(localeLabel("en-US"), "English (American)");
  assert.equal(localeLabel("en_GB"), "English (British)");
  assert.equal(localeLabel("de-DE"), "German");
  assert.equal(localeLabel("de"), "German");
  assert.equal(localeLabel("fr-CA"), "French (Canadian)");
});

test("flags fall back to a language's usual region", () => {
  assert.equal(localeFlag("en_GB"), "🇬🇧");
  assert.equal(localeFlag("ja"), "🇯🇵");
  assert.equal(localeFlag("xx"), "");
});

test("voice locales come from accents, native first", () => {
  const accents = [{ locale: "es-MX" }, { locale: "en-US", is_native: true }];
  assert.deepEqual(voiceLocales({ language: "en", locales: [], accents }), ["en-US", "es-MX"]);
  assert.deepEqual(voiceLocales({ language: "en", country: "GB", locales: [] }), ["en-GB"]);
});

test("share links open the Playground on the same line", () => {
  assert.equal(
    shareUrl("voice_1", " Friday at 2:30 PM? "),
    "https://play.cartesia.ai/voices/voice_1?q=voice_1&preview_text=Friday+at+2%3A30+PM%3F",
  );
  assert.equal(shareUrl("voice_1", ""), "https://play.cartesia.ai/voices/voice_1?q=voice_1");
});
