import type { AppBridge } from "@modelcontextprotocol/ext-apps/app-bridge";

type CallTool = NonNullable<AppBridge["oncalltool"]>;
type Result = Awaited<ReturnType<CallTool>>;

const SAMPLE_RATE = 24000;

/** A WAV that hums once per word, so playback and word timing can be checked by ear. */
function hum(text: string) {
  const words = text.split(/\s+/).map((word, i) => ({ word, start: i * 0.4, end: i * 0.4 + 0.3 }));
  const samples = new Int16Array(words.length * 0.4 * SAMPLE_RATE);
  for (const { start, end } of words) {
    for (let i = start * SAMPLE_RATE; i < end * SAMPLE_RATE; i++) {
      samples[Math.floor(i)] = Math.sin((i / SAMPLE_RATE) * 2 * Math.PI * 220) * 6000;
    }
  }
  const header = new DataView(new ArrayBuffer(44));
  const write = (at: number, tag: string) =>
    [...tag].forEach((char, i) => header.setUint8(at + i, char.charCodeAt(0)));
  write(0, "RIFF");
  header.setUint32(4, 36 + samples.byteLength, true);
  write(8, "WAVEfmt ");
  header.setUint32(16, 16, true);
  header.setUint16(20, 1, true);
  header.setUint16(22, 1, true);
  header.setUint32(24, SAMPLE_RATE, true);
  header.setUint32(28, SAMPLE_RATE * 2, true);
  header.setUint16(32, 2, true);
  header.setUint16(34, 16, true);
  write(36, "data");
  header.setUint32(40, samples.byteLength, true);
  const bytes = new Uint8Array([
    ...new Uint8Array(header.buffer),
    ...new Uint8Array(samples.buffer),
  ]);
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return { words, audio: btoa(binary) };
}

const toResult = (data: Record<string, unknown>, meta?: Record<string, unknown>): Result => ({
  content: [{ type: "text", text: JSON.stringify(data) }],
  structuredContent: data,
  _meta: meta,
});

const VOICE = {
  id: "db6b0ed5-d5d3-463d-ae85-518a07d3c2b4",
  name: "Skylar",
  tagline: "Friendly Guide",
  description: "Approachable American woman for customer support and scheduling.",
  gender: "feminine",
  age: "young_adult",
  use_cases: ["customer_support", "scheduling"],
  language: "en",
  accents: [
    { accent: "general-american", locale: "en-US", is_native: true },
    { accent: "castilian", locale: "es-ES", is_native: false },
    { accent: "mexican", locale: "es-MX", is_native: false },
    { accent: "israeli", locale: "he-IL", is_native: false },
    { accent: "standard-japanese", locale: "ja-JP", is_native: false },
  ],
};
const AGENT = {
  agentId: "agent_sample",
  agentName: "Parcel House",
  playgroundUrl: "https://play.cartesia.ai/agents/agent_sample",
  changes: [{ id: "initial_message", label: "Introduction", included: true }],
};
const LINE = "I have an opening on Thursday at 2:30 PM, or would Friday morning suit you better?";

export const SAMPLES: Record<string, { input: Record<string, unknown>; result: Result }> = {
  "voice-preview": { input: { voice_id: VOICE.id }, result: toResult(VOICE) },
  "tts-player": {
    input: { transcript: LINE, voice_id: VOICE.id },
    result: toResult({
      file_id: "file_sample",
      transcript: LINE,
      voice_id: VOICE.id,
      model_id: "sonic-latest",
      cartesia_version: "2026-08-14",
      output_format: { container: "wav", encoding: "pcm_s16le", sample_rate: 44100 },
      download_url: `data:audio/wav;base64,${hum(LINE).audio}`,
    }),
  },
  "managed-agent-preview": {
    input: { agent_id: AGENT.agentId },
    result: toResult(AGENT, { configOverrides: {}, dynamicVariables: {} }),
  },
};

export const callTool: CallTool = async ({ name, arguments: args = {} }) => {
  console.info("Tool call", name, args);
  await new Promise((resolve) => setTimeout(resolve, 600));
  if (name === "get_voice") return toResult(VOICE);
  if (name === "text_to_speech") {
    const { words, audio } = hum(String(args.transcript));
    return toResult({ words }, { audio });
  }
  return { isError: true, content: [{ type: "text", text: "Not available in the dev host." }] };
};
