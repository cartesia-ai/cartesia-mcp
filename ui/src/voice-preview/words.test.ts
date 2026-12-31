import assert from "node:assert/strict";
import { test } from "node:test";

import { type Stamp, spokenIndex, type Token, timeWords } from "./words.ts";

// The API stamps each character of scripts written without spaces.
const perCharacter = (text: string): Stamp[] =>
  [...text].map((word, i) => ({ word, start: i * 0.1, end: (i + 1) * 0.1 }));
const words = (tokens: Token[]) =>
  tokens.filter((token) => token.isWord).map(({ text, start }) => [text, start]);
const texts = (tokens: Token[]) => words(tokens).map(([text]) => String(text));

test("spaced and right-to-left scripts keep the API's timing", () => {
  const text = "שלום, אני סקיילר.";
  const stamps = [
    { word: "שלום,", start: 0.04, end: 0.5 },
    { word: "אני", start: 0.6, end: 0.8 },
    { word: "סקיילר.", start: 0.9, end: 1.5 },
  ];
  const tokens = timeWords(text, stamps, 2, "he");
  assert.deepEqual(words(tokens), [
    ["שלום", 0.04],
    ["אני", 0.6],
    ["סקיילר", 0.9],
  ]);
  assert.equal(tokens.map((token) => token.text).join(""), text);
});

test("Japanese, Chinese and Thai are split into real words", () => {
  const japanese = "こんにちは、スカイラーです。";
  const tokens = timeWords(japanese, perCharacter(japanese), 2, "ja");
  assert.equal(texts(tokens)[0], "こんにちは");
  assert.ok(texts(tokens).length >= 3);

  const chinese = "你好，我是斯凯勒。";
  assert.ok(texts(timeWords(chinese, perCharacter(chinese), 1, "zh")).includes("你好"));

  const thai = "สวัสดีค่ะ ฉันชื่อสกายลาร์";
  const thaiWords = texts(timeWords(thai, perCharacter(thai), 2, "th"));
  assert.ok(thaiWords.length >= 3);
  assert.ok(thaiWords.every((word) => !/^\p{M}/u.test(word)));
});

test("without timestamps, words are spread across the clip by length", () => {
  // "a" weighs 2 and "longer" weighs 7.
  assert.deepEqual(words(timeWords("a longer", [], 9, "en")), [
    ["a", 0],
    ["longer", 2],
  ]);
});

test("the spoken word holds through pauses", () => {
  const stamps = [
    { word: "one", start: 0.2, end: 0.4 },
    { word: "two", start: 0.6, end: 0.8 },
  ];
  const tokens = timeWords("one two", stamps, 1, "en");
  const spokenAt = (time: number) => tokens[spokenIndex(tokens, time)]?.text;
  assert.equal(spokenAt(0.1), undefined);
  assert.equal(spokenAt(0.5), "one");
  assert.equal(spokenAt(2), "two");
});
