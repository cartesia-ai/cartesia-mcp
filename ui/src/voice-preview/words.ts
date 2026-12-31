/** Which word a clip is speaking: from the API's timestamps, or estimated without them. */

export type Stamp = { word: string; start: number; end: number };
export type Token = { text: string; isWord: boolean; start: number };

/** Spreads words across a clip by length. The extra unit is the gap after each word. */
function estimateStarts(words: string[], duration: number) {
  const total = words.reduce((sum, word) => sum + word.length + 1, 0);
  let before = 0;
  return words.map((word) => {
    const start = (before / total) * duration;
    before += word.length + 1;
    return start;
  });
}

/**
 * Where each timestamp sits in the transcript. The API reports words for spaced
 * scripts but single characters for Japanese, Chinese and Thai, so timestamps are
 * matched by position rather than by count.
 */
function locateStamps(text: string, stamps: Stamp[]) {
  const located: { from: number; to: number; start: number; end: number }[] = [];
  let cursor = 0;
  for (const { word, start, end } of stamps) {
    const from = text.indexOf(word, cursor);
    // A far match is a different occurrence of the same word.
    if (!word || from < 0 || from - cursor > 40) continue;
    cursor = from + word.length;
    located.push({ from, to: cursor, start, end });
  }
  return located;
}

/** Splits a transcript into words and the text between them, with each word's start time. */
export function timeWords(text: string, stamps: Stamp[], duration: number, language: string) {
  // The language's own rules, since many scripts don't put spaces between words.
  const segments = [...new Intl.Segmenter(language, { granularity: "word" }).segment(text)];
  const located = locateStamps(text, stamps);
  const estimates = estimateStarts(
    segments.filter((segment) => segment.isWordLike).map((segment) => segment.segment),
    duration,
  );
  let spokenUntil = 0;
  let wordIndex = 0;
  return segments.map(({ segment, index, isWordLike }): Token => {
    if (!isWordLike) return { text: segment, isWord: false, start: Number.POSITIVE_INFINITY };
    const estimate = estimates[wordIndex++] ?? 0;
    if (located.length === 0) return { text: segment, isWord: true, start: estimate };
    const inside = located.filter(({ from, to }) => from < index + segment.length && to > index);
    // A word with no timestamp of its own starts where the last one ended.
    const start = inside[0]?.start ?? spokenUntil;
    spokenUntil = Math.max(spokenUntil, inside.at(-1)?.end ?? 0);
    return { text: segment, isWord: true, start };
  });
}

/** The token being spoken at `time`, or -1 before the first. It stays put through pauses. */
export function spokenIndex(tokens: Token[], time: number) {
  return tokens.findLastIndex((token) => token.isWord && token.start <= time);
}
