import type { App } from "@modelcontextprotocol/ext-apps";
import clsx from "clsx";
import { CodeXml, Download } from "lucide-react";
import { useEffect, useState } from "react";

import { useAudio } from "../shared/audio.ts";
import { ActionButton, PlayButton } from "../shared/button.tsx";
import { useCard } from "../shared/card.tsx";
import { copyText } from "../shared/clipboard.ts";
import { callTool, errorText, isRecord, readData } from "../shared/tool-result.ts";
import { FLAT, usePeaks } from "./peaks.ts";
import {
  audioMimeType,
  canBuildCurl,
  curlSnippet,
  type Generation,
  outputFilename,
} from "./request.ts";
import { Waveform } from "./waveform.tsx";

const NO_GENERATION: Generation = {};

/** "Skylar · Friendly Guide", once the voice's details arrive. */
function useVoiceLabel(app: App | null, voiceId: string | undefined) {
  const [label, setLabel] = useState("Voice");
  useEffect(() => {
    setLabel("Voice");
    if (!app || !voiceId) return;
    let current = true;
    callTool(app, "get_voice", { voice_id: voiceId }).then(
      (data) => {
        const voice = isRecord(data?.voice) ? data.voice : data;
        const parts = [voice?.name, voice?.tagline].filter((part) => typeof part === "string");
        if (current && parts.length) setLabel(parts.join(" · "));
      },
      // The generic label is fine without them.
      () => {},
    );
    return () => {
      current = false;
    };
  }, [app, voiceId]);
  return label;
}

function describeNoAudio({ file_path: path }: Generation) {
  return path ? `Saved to ${path}` : "No preview available";
}

/** Saves the clip through the chat app, or opens its link if the app can't save files. */
async function download(app: App, generation: Generation, url: string) {
  const request = app.getHostCapabilities()?.downloadFile
    ? app.downloadFile({
        contents: [
          {
            type: "resource_link",
            uri: url,
            name: outputFilename(generation),
            mimeType: audioMimeType(generation.output_format?.container),
          },
        ],
      })
    : app.openLink({ url });
  return request.then(
    (result) => !result.isError,
    () => false,
  );
}

export function TtsPlayer() {
  const { audio, playing } = useAudio();
  const { app, result, failure } = useCard("Cartesia TTS Player", () => audio.pause());
  const [expanded, setExpanded] = useState(false);
  const [broken, setBroken] = useState(false);

  const isReady = result && !result.isError;
  const generation = (isReady && (readData(result) as Generation)) || NO_GENERATION;
  const link = generation.download_url ?? undefined;
  // The dev host has no real files, so it plays a `data:` link.
  const url = import.meta.env.DEV || link?.startsWith("https://") ? link : undefined;
  const voiceLabel = useVoiceLabel(app, generation.voice_id);
  const peaks = usePeaks(url);

  useEffect(() => {
    setBroken(false);
    if (!url) return;
    const fail = () => setBroken(true);
    audio.addEventListener("error", fail);
    audio.src = url;
    return () => {
      audio.removeEventListener("error", fail);
      audio.removeAttribute("src");
      audio.load();
    };
  }, [audio, url]);

  let note = failure;
  if (result?.isError) note = errorText(result, "Couldn’t generate the audio.");
  else if (isReady && !url) note = describeNoAudio(generation);
  else if (broken) note = "Couldn’t load the audio.";
  else if (peaks === "failed") note = "Waveform unavailable";

  const { transcript } = generation;
  const sampleRate = generation.output_format?.sample_rate;
  const capabilities = app?.getHostCapabilities();
  const canDownload = capabilities?.downloadFile || capabilities?.openLinks;

  return (
    <main className="flex flex-col gap-3 p-4">
      <div className="flex items-center gap-3">
        <PlayButton
          state={playing ? "playing" : "idle"}
          disabled={!url || broken}
          onClick={() => {
            if (playing) audio.pause();
            // Blocked without a click the browser trusts; the next one retries.
            else audio.play().catch(() => {});
          }}
        />
        <div className="min-w-0 flex-1">
          {transcript ? (
            <button
              type="button"
              dir="auto"
              aria-expanded={expanded}
              onClick={() => setExpanded(!expanded)}
              className={clsx(
                "block w-full text-start font-medium",
                expanded ? "whitespace-pre-wrap" : "truncate",
              )}
            >
              {transcript}
            </button>
          ) : (
            <p className="font-medium">{result || failure ? "Audio" : "Generating audio…"}</p>
          )}
          <p className="truncate text-xs text-muted-foreground">
            {voiceLabel}
            {sampleRate && ` · ${(sampleRate / 1000).toFixed(1)} kHz`}
          </p>
        </div>
        <div className="flex">
          {canBuildCurl(generation) && (
            <ActionButton
              icon={CodeXml}
              label="Copy as curl"
              action={() => copyText(curlSnippet(generation))}
            />
          )}
          {app && url && canDownload && (
            <ActionButton
              icon={Download}
              label="Download audio"
              action={() => download(app, generation, url)}
            />
          )}
        </div>
      </div>
      {url && !broken && (
        <Waveform audio={audio} playing={playing} peaks={peaks === "failed" ? FLAT : peaks} />
      )}
      {note && (
        <p role="status" className="text-xs wrap-anywhere text-muted-foreground">
          {note}
        </p>
      )}
    </main>
  );
}
