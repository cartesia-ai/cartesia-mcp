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

/** @param {string} locale BCP-47 tag such as `en-US` */
export function localeLabel(locale) {
  const tag = String(locale ?? "").replace("_", "-");
  if (!tag) return "";
  const [lang, region] = tag.split("-");
  try {
    const names = new Intl.DisplayNames(["en"], { type: "language" });
    const language = names.of(lang) ?? lang;
    if (!region) return language;
    const code = region.toUpperCase();
    // Only languages with several common accents need the region: `de-DE` is just German.
    if (!MULTI_ACCENT.has(lang.toLowerCase()) && DEFAULT_REGIONS[lang.toLowerCase()] === code) {
      return language;
    }
    if (REGION_ADJECTIVES[code]) return `${language} (${REGION_ADJECTIVES[code]})`;
    const regions = new Intl.DisplayNames(["en"], { type: "region" });
    return `${language} (${regions.of(code) ?? region})`;
  } catch {
    return tag;
  }
}

const MULTI_ACCENT = new Set(["en", "es", "pt", "fr", "zh", "ar"]);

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
  AR: "Argentine",
  BR: "Brazilian",
};

// Region to show when a locale names only a language.
const DEFAULT_REGIONS = {
  en: "US",
  es: "ES",
  fr: "FR",
  de: "DE",
  it: "IT",
  pt: "BR",
  ja: "JP",
  zh: "CN",
  ko: "KR",
  hi: "IN",
  nl: "NL",
  pl: "PL",
  ru: "RU",
  sv: "SE",
  tr: "TR",
  ar: "SA",
  he: "IL",
  id: "ID",
  vi: "VN",
  th: "TH",
  uk: "UA",
  da: "DK",
  fi: "FI",
  no: "NO",
  el: "GR",
  cs: "CZ",
  ro: "RO",
  hu: "HU",
  ms: "MY",
  tl: "PH",
  bn: "BD",
  ta: "IN",
  te: "IN",
};

/** Flag emoji for a BCP-47 tag such as `en-US`, or "" when there is no region. */
export function localeFlag(locale) {
  const [lang, region] = String(locale ?? "").replace("_", "-").split("-");
  const code = (region || DEFAULT_REGIONS[lang?.toLowerCase()] || "").toUpperCase();
  if (!/^[A-Z]{2}$/.test(code)) return "";
  return String.fromCodePoint(...[...code].map((c) => 0x1f1e6 + c.charCodeAt(0) - 65));
}

/** `young_adult` → `Young Adult`. */
export function titleCase(text) {
  return String(text ?? "")
    .replace(/[_-]+/g, " ")
    .trim()
    .replace(/\b\p{L}/gu, (c) => c.toUpperCase());
}

/**
 * Locales the voice speaks, native first. Library voices list them in
 * `accents`; `locales` is often empty, and `language` + `country` is the floor.
 */
export function voiceLocales(v) {
  const entries = [
    ...(Array.isArray(v?.accents) ? v.accents : []),
    ...(Array.isArray(v?.locales) ? v.locales : []),
  ];
  const tags = entries
    .map((e) => ({ tag: typeof e === "string" ? e : e?.locale, native: e?.is_native === true }))
    .filter((e) => typeof e.tag === "string" && e.tag)
    .sort((a, b) => Number(b.native) - Number(a.native))
    .map((e) => e.tag);
  if (!tags.length && typeof v?.language === "string" && v.language) {
    tags.push(typeof v.country === "string" && v.country ? `${v.language}-${v.country}` : v.language);
  }
  return [...new Set(tags)];
}

const PLAYGROUND_VOICES = "https://play.cartesia.ai/voices/";

/**
 * Playground link that opens the voice with `text` ready to play, e.g.
 * `https://play.cartesia.ai/voices/<id>?q=<id>&preview_text=Hi+there`.
 */
export function shareUrl(voiceId, text) {
  const id = String(voiceId ?? "");
  const params = new URLSearchParams({ q: id });
  const line = String(text ?? "").trim();
  if (line) params.set("preview_text", line);
  return `${PLAYGROUND_VOICES}${encodeURIComponent(id)}?${params}`;
}

/**
 * @typedef {{ text: string, isWord: boolean, start: number, end: number }} TimedToken
 */

/** Word segments of `text`, using the locale's rules where the runtime has them. */
function segmentWords(text, locale) {
  if (typeof Intl.Segmenter === "function") {
    try {
      const segmenter = new Intl.Segmenter(locale || undefined, { granularity: "word" });
      return [...segmenter.segment(text)].map((s) => ({
        text: s.segment,
        index: s.index,
        isWord: Boolean(s.isWordLike),
      }));
    } catch {
      /* unknown locale: fall through */
    }
  }
  let index = 0;
  return tokenize(text).map((t) => {
    const seg = { text: t.text, index, isWord: t.isWord };
    index += t.text.length;
    return seg;
  });
}

/**
 * Where each API timestamp sits in the transcript, as character ranges. The API
 * reports words for spaced scripts but single characters (or code points) for
 * Japanese, Chinese and Thai, so match by position rather than by count.
 */
function stampRanges(text, stamps) {
  const ranges = [];
  let cursor = 0;
  for (const stamp of stamps) {
    const piece = String(stamp?.word ?? "");
    if (!piece || !Number.isFinite(stamp.start)) continue;
    const at = text.indexOf(piece, cursor);
    if (at < 0 || at - cursor > 40) continue;
    ranges.push({ from: at, to: at + piece.length, start: stamp.start, end: stamp.end });
    cursor = at + piece.length;
  }
  return ranges;
}

/**
 * Split a transcript into display tokens and give each word its timing.
 * Words follow the locale's segmenter, so CJK and Thai get real words instead
 * of one token per sentence or per combining mark. A word's span covers the
 * timestamps inside it; with no timestamps, timing is spread by word length.
 * @param {string} text
 * @param {{word:string,start:number,end:number}[]} stamps
 * @param {number} duration clip length, for the estimate
 * @param {string} [locale]
 * @returns {{ tokens: TimedToken[], exact: boolean }}
 */
export function timedTokens(text, stamps, duration, locale) {
  const source = String(text ?? "");
  const segments = segmentWords(source, locale);
  const ranges = stampRanges(source, Array.isArray(stamps) ? stamps : []);
  const words = segments.filter((s) => s.isWord);
  const exact = ranges.length > 0;

  if (!exact) {
    const estimate = proportionalTimings(
      words.map((w) => w.text),
      duration,
    );
    let i = 0;
    return {
      tokens: segments.map((s) => {
        const t = s.isWord ? estimate[i++] : null;
        return {
          text: s.text,
          isWord: s.isWord,
          start: t?.start ?? Number.POSITIVE_INFINITY,
          end: t?.end ?? Number.POSITIVE_INFINITY,
        };
      }),
      exact,
    };
  }

  let previousEnd = 0;
  const tokens = segments.map((s) => {
    if (!s.isWord) return { text: s.text, isWord: false, start: Infinity, end: Infinity };
    const from = s.index;
    const to = s.index + s.text.length;
    const inside = ranges.filter((r) => r.from < to && r.to > from);
    // A word with no stamp of its own (rare) starts where the last one ended.
    const start = inside.length ? Math.min(...inside.map((r) => r.start)) : previousEnd;
    const end = inside.length ? Math.max(...inside.map((r) => r.end)) : start;
    previousEnd = Math.max(previousEnd, end);
    return { text: s.text, isWord: true, start, end };
  });
  return { tokens, exact };
}
