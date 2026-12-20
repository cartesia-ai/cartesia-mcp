import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { resolveTheme } from "./theme.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const html = readFileSync(join(root, "tts-player.html"), "utf8");
const mainJs = readFileSync(join(root, "src/main.js"), "utf8");

test("host theme wins over system preference", () => {
  assert.equal(resolveTheme("light", true), "light");
  assert.equal(resolveTheme("dark", false), "dark");
});

test("missing host theme follows prefers-color-scheme", () => {
  assert.equal(resolveTheme(undefined, true), "dark");
  assert.equal(resolveTheme(undefined, false), "light");
  assert.equal(resolveTheme("auto", true), "dark");
});

test("player CSS supports light and dark via light-dark() and MCP tokens", () => {
  assert.match(html, /color-scheme:\s*light\s+dark/);
  assert.match(html, /--color-background-primary:\s*light-dark\(/);
  assert.match(html, /--color-text-primary:\s*light-dark\(/);
  assert.match(html, /--color-text-secondary:\s*light-dark\(/);
  assert.match(html, /background:\s*var\(--color-background-primary\)/);
  assert.match(html, /color:\s*var\(--color-text-primary\)/);
  // Dark-only lock would break light hosts.
  assert.doesNotMatch(html, /color-scheme:\s*dark\s*;/);
});

test("player wires MCP Apps host theme autodetection", () => {
  assert.match(mainJs, /applyThemeFromHostContext/);
  assert.match(mainJs, /hostcontextchanged/);
  assert.match(mainJs, /getHostContext/);
});
