/** What the card shows about a voice from `get_voice`. */

export type Voice = {
  id?: string;
  name?: string;
  tagline?: string | null;
  description?: string | null;
  gender?: string | null;
  age?: string | number | null;
  age_group?: string | null;
  use_cases?: string[] | null;
  language?: string | null;
  country?: string | null;
  accents?: (Locale | string)[] | null;
  locales?: (Locale | string)[] | null;
};
type Locale = { locale?: string | null; accent?: string | null; is_native?: boolean | null };
/** `accent` is the ID the API takes. Only voices that list their accents have one. */
export type Accent = { locale: string; accent?: string };

const LANGUAGE_NAMES = new Intl.DisplayNames(["en"], { type: "language" });

/** The language alone, since the API rejects some of the locales that voices list. */
export const localeLanguage = (tag: string) => tag.split("-")[0] || "en";

/** `en-GB` → `British English` */
export function localeLabel(tag: string) {
  try {
    return LANGUAGE_NAMES.of(tag) ?? tag;
  } catch {
    return tag;
  }
}

/** The flag emoji for a locale, or "" when it has no known region. */
export function localeFlag(tag: string) {
  let region: string | undefined;
  try {
    // A tag that names only a language gets that language's most likely region.
    region = new Intl.Locale(tag).maximize().region;
  } catch {
    return "";
  }
  if (!region || !/^[A-Z]{2}$/.test(region)) return "";
  return String.fromCodePoint(...[...region].map((char) => 0x1f1e6 + char.charCodeAt(0) - 65));
}

/** One accent for each locale a voice speaks, native first. */
export function voiceAccents({ accents, locales, language, country }: Voice): Accent[] {
  const found = new Map<string, Accent>();
  const entries = [...(accents ?? []), ...(locales ?? [])]
    .map((entry) => (typeof entry === "string" ? { locale: entry } : entry))
    .sort((a: Locale, b: Locale) => Number(b.is_native ?? false) - Number(a.is_native ?? false));
  for (const { locale, accent } of entries) {
    const tag = locale?.replaceAll("_", "-");
    if (tag && !found.has(tag)) found.set(tag, { locale: tag, accent: accent ?? undefined });
  }
  if (found.size === 0 && language) {
    return [{ locale: country ? `${language}-${country}` : language }];
  }
  return [...found.values()];
}

/** `young_adult` → `Young Adult` */
export function titleCase(text: string) {
  return text
    .replace(/[_-]+/g, " ")
    .trim()
    .replace(/\b\p{L}/gu, (char) => char.toUpperCase());
}

const SAMPLE_LINES: Record<string, (name: string) => string> = {
  es: (n) => `Hola, soy ${n}. Así es como sueno.`,
  fr: (n) => `Bonjour, je suis ${n}. Voici un aperçu de ma voix.`,
  de: (n) => `Hallo, ich bin ${n}. So klinge ich.`,
  it: (n) => `Ciao, sono ${n}. Ecco come suono.`,
  pt: (n) => `Olá, eu sou ${n}. É assim que eu soo.`,
  nl: (n) => `Hoi, ik ben ${n}. Zo klink ik.`,
  // Non-Latin scripts leave the name out rather than mixing scripts mid-sentence.
  he: () => "שלום! ככה נשמע הקול שלי.",
  ar: () => "مرحبا! هكذا يبدو صوتي.",
  ja: () => "こんにちは。これが私の声です。",
  zh: () => "你好！这就是我的声音。",
  ko: () => "안녕하세요! 제 목소리는 이렇습니다.",
  hi: () => "नमस्ते! मेरी आवाज़ ऐसी है।",
  ta: () => "வணக்கம்! என் குரல் இப்படித்தான் இருக்கும்.",
  ru: () => "Привет! Вот как звучит мой голос.",
  uk: () => "Привіт! Ось так звучить мій голос.",
  th: () => "สวัสดี นี่คือเสียงของฉัน",
};

/** What the voice says until the user writes something else. */
export function sampleLine(name: string, language: string) {
  const english = (n: string) => `Hi, I'm ${n}. Here's a quick preview of how I sound.`;
  return (SAMPLE_LINES[language] ?? english)(name);
}

/** A Playground link that opens the voice with `text` ready to play. */
export function shareUrl(voiceId: string, text: string) {
  const params = new URLSearchParams({ q: voiceId });
  if (text.trim()) params.set("preview_text", text.trim());
  return `https://play.cartesia.ai/voices/${encodeURIComponent(voiceId)}?${params}`;
}
