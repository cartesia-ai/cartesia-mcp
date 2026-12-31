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
type Locale = { locale?: string | null; is_native?: boolean | null };

const MULTI_ACCENT = new Set(["en", "es", "pt", "fr", "zh", "ar"]);

const REGION_ADJECTIVES: Record<string, string> = {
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
const DEFAULT_REGIONS: Record<string, string> = {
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

const LANGUAGE_NAMES = new Intl.DisplayNames(["en"], { type: "language" });
const REGION_NAMES = new Intl.DisplayNames(["en"], { type: "region" });

function parseLocale(tag: string) {
  const [language = "", region = ""] = tag.split(/[-_]/);
  return { language: language.toLowerCase(), region: region.toUpperCase() };
}

/** The two-letter language `text_to_speech` takes. */
export const localeLanguage = (tag: string) => parseLocale(tag).language;

/** `en-GB` → `English (British)` */
export function localeLabel(tag: string) {
  const { language, region } = parseLocale(tag);
  try {
    const name = LANGUAGE_NAMES.of(language) ?? language;
    // Only languages with several common accents need their usual region: `de-DE` is just German.
    const isUsual = DEFAULT_REGIONS[language] === region && !MULTI_ACCENT.has(language);
    if (!region || isUsual) return name;
    return `${name} (${REGION_ADJECTIVES[region] ?? REGION_NAMES.of(region) ?? region})`;
  } catch {
    return tag;
  }
}

/** The flag emoji for a locale, or "" when it has no known region. */
export function localeFlag(tag: string) {
  const { language, region } = parseLocale(tag);
  const code = region || DEFAULT_REGIONS[language] || "";
  if (!/^[A-Z]{2}$/.test(code)) return "";
  return String.fromCodePoint(...[...code].map((char) => 0x1f1e6 + char.charCodeAt(0) - 65));
}

/** The locales a voice speaks, native first. Library voices list them under `accents`. */
export function voiceLocales({ accents, locales, language, country }: Voice) {
  const tags = [...(accents ?? []), ...(locales ?? [])]
    .map((entry) => (typeof entry === "string" ? { locale: entry } : entry))
    .sort((a: Locale, b: Locale) => Number(b.is_native ?? false) - Number(a.is_native ?? false))
    .flatMap(({ locale }) => locale || []);
  if (tags.length === 0 && language) tags.push(country ? `${language}-${country}` : language);
  return [...new Set(tags)];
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
