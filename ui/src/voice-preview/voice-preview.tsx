import { useViewState } from "@modelcontextprotocol/ext-apps/react";
import { ChevronDown, Share2 } from "lucide-react";
import { useEffect, useRef } from "react";

import { ActionButton, Button, PlayButton } from "../shared/button.tsx";
import { useCard } from "../shared/card.tsx";
import { copyText } from "../shared/clipboard.ts";
import { errorText, isRecord, readData } from "../shared/tool-result.ts";
import { useClips } from "./clips.ts";
import { Details } from "./details.tsx";
import { ScriptBox } from "./script-box.tsx";
import {
  type Accent,
  localeFlag,
  localeLabel,
  localeLanguage,
  sampleLine,
  shareUrl,
  type Voice,
  voiceAccents,
} from "./voice.ts";

const GENDERS: Record<string, string> = {
  masculine: "Male",
  feminine: "Female",
  gender_neutral: "Neutral",
};

/** The user's changes, which the chat app keeps if it supports that. `null` means unchanged. */
type Draft = { version: 1; text: string | null; locale: string | null };
const UNCHANGED: Draft = { version: 1, text: null, locale: null };

type LocalePickerProps = { locales: string[]; value: string; onChange: (locale: string) => void };

function LocalePicker({ locales, value, onChange }: LocalePickerProps) {
  const current = (
    <>
      <span aria-hidden="true">{localeFlag(value)}</span>
      <span className="truncate">{localeLabel(value)}</span>
    </>
  );
  const pill = "relative flex h-8 max-w-56 items-center gap-1.5 rounded-full bg-field px-3";
  if (locales.length === 1) return <span className={pill}>{current}</span>;
  return (
    <span
      className={`${pill} transition-colors hover:bg-field-hover has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-focus`}
    >
      {current}
      <ChevronDown aria-hidden="true" className="size-3.5 text-muted-foreground" />
      {/* Invisible over the pill, so it opens the system's own picker, which a small frame can't clip. */}
      <select
        aria-label="Language and accent"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="absolute inset-0 cursor-pointer opacity-0"
      >
        {locales.map((locale) => (
          <option key={locale} value={locale}>
            {`${localeFlag(locale)} ${localeLabel(locale)}`.trim()}
          </option>
        ))}
      </select>
    </span>
  );
}

function Loading() {
  return (
    <main aria-busy="true" className="flex animate-pulse flex-col items-center gap-3 px-4 py-6">
      <span className="sr-only">Loading voice…</span>
      <div className="size-14 rounded-full bg-muted" />
      <div className="h-4 w-24 rounded bg-muted" />
      <div className="h-3.5 w-48 rounded bg-muted" />
      <div className="mt-2 h-32 w-full rounded-2xl bg-muted" />
    </main>
  );
}

export function VoicePreview() {
  const stopRef = useRef<() => void>(undefined);
  const { app, result, failure } = useCard("Cartesia Voice Preview", () => stopRef.current?.());
  const [saved, setDraft] = useViewState<Draft>(app, UNCHANGED);
  // It may come from an older version of this card.
  const draft = saved.version === 1 ? saved : UNCHANGED;
  const editor = useRef<HTMLTextAreaElement>(null);

  const data = result && !result.isError ? readData(result) : undefined;
  const voice = (isRecord(data?.voice) ? data.voice : data) as Voice | undefined;
  const voiceId = voice?.id;
  const { player, prepare, play, stop, loading, error, speaking } = useClips(app, voiceId);
  useEffect(() => {
    stopRef.current = stop;
  }, [stop]);

  const name = voice?.name?.trim() || "Voice";
  const accents = voice ? voiceAccents(voice) : [];
  const locales = accents.map(({ locale }) => locale);
  const { locale, accent }: Accent = accents.find((item) => item.locale === draft.locale) ??
    accents[0] ?? { locale: "en" };
  const sample = sampleLine(name, localeLanguage(locale));
  const line = { text: draft.text ?? sample, locale, accent };
  const isEdited = draft.text !== null;

  // Edited lines wait for Play, since each one costs credits.
  useEffect(() => {
    if (!isEdited) prepare({ text: sample, locale, accent })?.catch(() => {});
  }, [prepare, isEdited, sample, locale, accent]);

  if (result?.isError || failure) {
    const reason = result ? errorText(result, "Couldn’t load this voice.") : failure;
    return (
      <main role="alert" className="p-4">
        {reason}
      </main>
    );
  }
  if (!voice || !voiceId) return <Loading />;

  const stamps = speaking(line);
  const canPlay = line.text.trim().length > 0;
  const subtitle = [voice.tagline?.trim(), GENDERS[voice.gender ?? ""]].filter(Boolean).join(" · ");
  const change = (next: Partial<Draft>) => {
    stop();
    setDraft({ ...draft, ...next });
  };
  const toggle = () => {
    if (stamps || loading) stop();
    else if (canPlay) void play(line);
  };
  let state: "idle" | "loading" | "playing" = "idle";
  if (loading) state = "loading";
  else if (stamps) state = "playing";

  return (
    <main className="relative">
      <div className="absolute top-2 right-2">
        <ActionButton
          icon={Share2}
          label="Copy link"
          action={() => copyText(shareUrl(voiceId, line.text))}
        />
      </div>
      <header className="flex flex-col items-center gap-0.5 px-12 pt-5 pb-3 text-center">
        <PlayButton size="lg" state={state} disabled={!canPlay} onClick={toggle} />
        <h1 className="mt-2 max-w-full truncate text-base font-medium">{name}</h1>
        {subtitle && <p className="text-muted-foreground">{subtitle}</p>}
        {locales.length > 0 && (
          <div className="mt-2">
            <LocalePicker
              locales={locales}
              value={locale}
              onChange={(next) => change({ locale: next })}
            />
          </div>
        )}
      </header>
      <div className="px-4 pb-4">
        <div className="rounded-2xl border border-transparent bg-field px-4 pt-3 pb-2 transition-colors focus-within:border-control-border-hover">
          <ScriptBox
            player={player}
            line={line}
            stamps={stamps}
            editor={editor}
            onChange={(text) => change({ text })}
            onPlay={toggle}
          />
          <div className="mt-1 flex h-8 items-center justify-between gap-2 text-xs text-muted-foreground">
            <p role="status" className={error ? "text-destructive-text" : ""}>
              {error ?? (isEdited ? "Your text" : "Sample line · edit to try your own")}
            </p>
            {isEdited && (
              <Button
                variant="ghost"
                size="sm"
                className="-mr-3"
                onClick={() => {
                  change({ text: null });
                  editor.current?.focus();
                }}
              >
                Reset
              </Button>
            )}
          </div>
        </div>
      </div>
      <Details voice={voice} voiceId={voiceId} />
    </main>
  );
}
