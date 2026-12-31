/**
 * Rebuilds the `POST /tts/bytes` request from the fields `text_to_speech`
 * returns to MCP Apps clients, so the copied curl reproduces the clip.
 */

const MIME_TYPES: Record<string, string> = { mp3: "audio/mpeg", wav: "audio/wav" };

export type Generation = {
  transcript?: string;
  voice_id?: string;
  model_id?: string;
  cartesia_version?: string;
  language?: string | null;
  accent?: string | null;
  speed?: number | string | null;
  volume?: number | string | null;
  emotion?: unknown;
  duration?: number | null;
  pronunciation_dict_id?: string | null;
  output_format?: {
    container?: string;
    encoding?: string;
    sample_rate?: number;
    bit_rate?: number;
  } | null;
  file_id?: string | null;
  file_path?: string | null;
  download_url?: string | null;
};

export function audioMimeType(container = "") {
  return MIME_TYPES[container] ?? "application/octet-stream";
}

function shellQuote(value: string) {
  return `'${value.replaceAll("'", `'\\''`)}'`;
}

/**
 * True when the result carries every field the request needs. Without them
 * the snippet would silently diverge from the real clip, so the button hides.
 */
export function canBuildCurl(payload: Generation) {
  const format = payload.output_format;
  return Boolean(
    payload.transcript &&
      payload.voice_id &&
      payload.model_id &&
      payload.cartesia_version &&
      format?.container &&
      format?.sample_rate,
  );
}

export function outputFilename(payload: Generation) {
  const slug = String(payload.file_id || "clip")
    .replace(/^file_/, "")
    .slice(-6)
    .toLowerCase();
  const ext = String(payload.output_format?.container || "wav").replace(/[^a-z0-9]/gi, "");
  return `cartesia-${payload.model_id || "sonic"}-${slug}.${ext || "wav"}`;
}

export function curlSnippet(payload: Generation) {
  const format = payload.output_format ?? {};
  const generation = {
    speed: payload.speed ?? undefined,
    volume: payload.volume ?? undefined,
    emotion: payload.emotion ?? undefined,
  };
  // JSON.stringify leaves out undefined fields.
  const body = {
    model_id: payload.model_id,
    transcript: payload.transcript,
    voice: payload.voice_id,
    language: payload.language || undefined,
    accent: payload.accent || undefined,
    output_format: {
      container: format.container,
      encoding: format.encoding || undefined,
      sample_rate: format.sample_rate,
      bit_rate: format.bit_rate || undefined,
    },
    generation_config: Object.values(generation).some((value) => value !== undefined)
      ? generation
      : undefined,
    pronunciation_dict_id: payload.pronunciation_dict_id || undefined,
    duration: payload.duration ?? undefined,
  };

  return [
    "curl -s -X POST https://api.cartesia.ai/tts/bytes \\",
    `-H "Cartesia-Version: ${payload.cartesia_version}" \\`,
    '-H "X-API-Key: $CARTESIA_API_KEY" \\',
    '-H "Content-Type: application/json" \\',
    `-d ${shellQuote(JSON.stringify(body))} \\`,
    `-o ${outputFilename(payload)}`,
  ].join("\n");
}
