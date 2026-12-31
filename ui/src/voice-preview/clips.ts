import type { App } from "@modelcontextprotocol/ext-apps";
import { useCallback, useEffect, useRef, useState } from "react";

import { errorText, isRecord, readData, type ToolResult } from "../shared/tool-result.ts";
import { createPlayer } from "./player.ts";
import { type Accent, localeLanguage } from "./voice.ts";
import type { Stamp } from "./words.ts";

/** What to say, and in which language and accent. */
export type Line = Accent & { text: string };
type Clip = { audio: Uint8Array; stamps: Stamp[] };

const isStamp = (value: unknown): value is Stamp =>
  isRecord(value) && typeof value.word === "string" && typeof value.start === "number";

async function generate(app: App, voiceId: string, { text, locale, accent }: Line): Promise<Clip> {
  const result = (await app.callServerTool({
    name: "text_to_speech",
    arguments: {
      transcript: text,
      voice_id: voiceId,
      language: localeLanguage(locale),
      accent,
      output_format: { container: "wav", encoding: "pcm_s16le", sample_rate: 44100 },
      word_timestamps: true,
      // The card only plays the clip. Not saving it skips an upload of about 3 seconds.
      save: false,
    },
  })) as ToolResult;
  if (result.isError) throw new Error(errorText(result, "Couldn’t generate the audio."));
  const audio = result._meta?.audio;
  if (typeof audio !== "string") throw new Error("The clip came back without audio.");
  const words = readData(result)?.words;
  return {
    audio: Uint8Array.from(atob(audio), (char) => char.charCodeAt(0)),
    stamps: Array.isArray(words) ? words.filter(isStamp) : [],
  };
}

const keyOf = ({ text, locale }: Line) => `${locale}\n${text}`;

/** Generates and plays a voice's lines, keeping each clip in case it is played again. */
export function useClips(app: App | null, voiceId: string | undefined) {
  const [playing, setPlaying] = useState(false);
  const [player] = useState(() => createPlayer(setPlaying));
  const clips = useRef(new Map<string, Promise<Clip>>());
  /** The line a click on Play is waiting for, if it hasn't been stopped since. */
  const wanted = useRef<string>(undefined);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState<{ key: string; stamps: Stamp[] }>();
  const [error, setError] = useState<string>();

  useEffect(() => () => player.close(), [player]);
  useEffect(() => {
    clips.current.clear();
  }, [app, voiceId]);

  /** Generates a line, or returns its clip if there is one. */
  const prepare = useCallback(
    (line: Line) => {
      if (!app || !voiceId) return undefined;
      const key = keyOf(line);
      const existing = clips.current.get(key);
      if (existing) return existing;
      const clip = generate(app, voiceId, line);
      clips.current.set(key, clip);
      // Forget failures, so that Play tries again.
      clip.catch(() => clips.current.delete(key));
      return clip;
    },
    [app, voiceId],
  );

  const stop = useCallback(() => {
    wanted.current = undefined;
    setLoading(false);
    player.pause();
  }, [player]);

  async function play(line: Line) {
    player.unlock();
    setError(undefined);
    const key = keyOf(line);
    if (loaded?.key === key) {
      player.resume();
      return;
    }
    const clip = prepare(line);
    if (!clip) return;
    wanted.current = key;
    setLoading(true);
    try {
      const { audio, stamps } = await clip;
      if (wanted.current !== key) return;
      // Decoding empties the buffer it is given, so it gets a copy.
      await player.load(audio.slice().buffer);
      if (wanted.current !== key) return;
      setLoaded({ key, stamps });
      player.resume();
    } catch (cause) {
      if (wanted.current !== key) return;
      const isUnplayable = cause instanceof DOMException || !(cause instanceof Error);
      setError(isUnplayable ? "Couldn’t play this clip." : cause.message);
    }
    if (wanted.current === key) setLoading(false);
  }

  return {
    player,
    prepare,
    play,
    stop,
    loading,
    error,
    /** The word timing of `line` while it is being spoken. */
    speaking: (line: Line) =>
      playing && loaded?.key === keyOf(line) ? loaded.stamps : undefined,
  };
}
