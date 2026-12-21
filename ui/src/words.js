/**
 * Word timing for the voice preview transcript: real timestamps from the API
 * when present, otherwise an estimate spread across the clip by word length.
 */

/** @typedef {{ word: string, start: number, end: number }} TimedWord */

/**
 * Split text into display tokens: the words plus the whitespace between them,
 * so the rendered transcript keeps the original spacing.
 * @param {string} text
 * @returns {{ text: string, isWord: boolean }[]}
 */
export function tokenize(text) {
  return (String(text ?? "").match(/\s+|[^\s]+/g) ?? []).map((t) => ({
    text: t,
    isWord: !/^\s+$/.test(t),
  }));
}

/**
 * Spread `words` across `duration` in proportion to their length. Each word
 * also earns one unit for the gap after it, so short words still get a slice.
 * @param {string[]} words
 * @param {number} duration
 * @returns {TimedWord[]}
 */
export function proportionalTimings(words, duration) {
  if (!words.length || !(duration > 0)) return [];
  const weights = words.map((w) => w.length + 1);
  const total = weights.reduce((a, b) => a + b, 0);
  let t = 0;
  return words.map((word, i) => {
    const span = (weights[i] / total) * duration;
    const timed = { word, start: t, end: t + span };
    t += span;
    return timed;
  });
}

/**
 * Line timestamps up with the transcript's words. The API may split or merge
 * differently from whitespace, so match greedily by normalized text and fall
 * back to the proportional estimate when the two disagree.
 * @param {string[]} words transcript words, in order
 * @param {TimedWord[]} stamps API word timestamps
 * @param {number} duration clip length in seconds
 * @returns {{ timings: TimedWord[], exact: boolean }}
 */
export function alignTimings(words, stamps, duration) {
  if (!Array.isArray(stamps) || !stamps.length) {
    return { timings: proportionalTimings(words, duration), exact: false };
  }
  const norm = (s) => String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
  if (stamps.length === words.length) {
    return {
      timings: words.map((word, i) => ({ word, start: stamps[i].start, end: stamps[i].end })),
      exact: true,
    };
  }
  // Different counts: walk both lists, consuming stamps until their text covers the word.
  const out = [];
  let j = 0;
  for (const word of words) {
    const target = norm(word);
    if (j >= stamps.length) break;
    const start = stamps[j].start;
    let acc = norm(stamps[j].word);
    let end = stamps[j].end;
    j++;
    while (acc.length < target.length && j < stamps.length && target.startsWith(acc + norm(stamps[j].word))) {
      acc += norm(stamps[j].word);
      end = stamps[j].end;
      j++;
    }
    out.push({ word, start, end });
  }
  if (out.length !== words.length) {
    return { timings: proportionalTimings(words, duration), exact: false };
  }
  return { timings: out, exact: true };
}

/**
 * Index of the word being spoken at `time`, or -1 before the first word.
 * Between words the previous one stays lit, which reads as steadier.
 * @param {TimedWord[]} timings
 * @param {number} time
 */
export function activeWordIndex(timings, time) {
  let lo = 0;
  let hi = timings.length - 1;
  let found = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (timings[mid].start <= time) {
      found = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return found;
}

/** @param {number} rate */
export function sampleRateLabel(rate) {
  const khz = Number(rate) / 1000;
  return `${Number.isInteger(khz) ? khz : khz.toFixed(2).replace(/0$/, "")} kHz`;
}

/** @param {string} id e.g. `sonic-3-2026-01-12` or `sonic-latest` */
export function modelLabel(id) {
  const s = String(id ?? "");
  const m = /^sonic-(\d+)(?:[.-](\d+))?(?:-(\d{4}-\d{2}-\d{2}))?$/.exec(s);
  if (m) {
    const version = m[2] && !m[3] ? `${m[1]}.${m[2]}` : m[1];
    return m[3] ? `Sonic ${version} · ${m[3]}` : `Sonic ${version}`;
  }
  if (s === "sonic-latest") return "Sonic (latest)";
  if (s === "sonic-preview") return "Sonic (preview)";
  return s;
}

/** @param {string} locale BCP-47 tag such as `en-US` */
export function localeLabel(locale) {
  const tag = String(locale ?? "").replace("_", "-");
  if (!tag) return "";
  const [lang, region] = tag.split("-");
  try {
    const names = new Intl.DisplayNames(["en"], { type: "language" });
    const language = names.of(lang) ?? lang;
    if (!region) return language;
    const regions = new Intl.DisplayNames(["en"], { type: "region" });
    const place = regions.of(region.toUpperCase()) ?? region;
    return `${language} (${REGION_ADJECTIVES[region.toUpperCase()] ?? place})`;
  } catch {
    return tag;
  }
}

const REGION_ADJECTIVES = {
  US: "American",
  GB: "British",
  AU: "Australian",
  CA: "Canadian",
  IN: "Indian",
  IE: "Irish",
  NZ: "New Zealand",
  ZA: "South African",
  MX: "Mexican",
  ES: "Spain",
  BR: "Brazilian",
  PT: "Portugal",
  FR: "France",
};
