import { useEffect, useState } from "react";

const BAR_COUNT = 110;
/** A flat row says "no waveform", where a made-up one would look real. */
export const FLAT = Array.from({ length: BAR_COUNT }, () => 0.1);

async function readPeaks(url: string, signal: AbortSignal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const context = new AudioContext();
  try {
    const samples = (await context.decodeAudioData(await response.arrayBuffer())).getChannelData(0);
    const size = Math.max(1, Math.floor(samples.length / BAR_COUNT));
    const peaks = FLAT.map((_, bar) =>
      samples
        .subarray(bar * size, (bar + 1) * size)
        .reduce((peak, sample) => Math.max(peak, Math.abs(sample)), 0),
    );
    const loudest = Math.max(...peaks, 0.001);
    return peaks.map((peak) => peak / loudest);
  } finally {
    void context.close();
  }
}

/** A clip's loudness over time, from 0 to 1, or "failed" if it couldn't be read. */
export function usePeaks(url: string | undefined) {
  const [peaks, setPeaks] = useState<number[] | "failed">(FLAT);
  useEffect(() => {
    setPeaks(FLAT);
    if (!url) return;
    const abort = new AbortController();
    readPeaks(url, abort.signal).then(setPeaks, () => {
      if (!abort.signal.aborted) setPeaks("failed");
    });
    return () => abort.abort();
  }, [url]);
  return peaks;
}
