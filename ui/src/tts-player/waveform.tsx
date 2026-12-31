import { useEffect, useRef, useState } from "react";

import { formatTime, useAnimationFrame } from "../shared/audio.ts";

function Bars({ peaks, className }: { peaks: number[]; className: string }) {
  return (
    <div className={`absolute inset-0 flex items-end gap-px sm:gap-0.5 ${className}`}>
      {peaks.map((peak, i) => (
        <div
          // Bars never move, so their position identifies them.
          key={i}
          className="min-w-0 flex-1 rounded-full bg-current"
          style={{ height: `${10 + peak * 90}%` }}
        />
      ))}
    </div>
  );
}

type WaveformProps = { audio: HTMLAudioElement; playing: boolean; peaks: number[] };

export function Waveform({ audio, playing, peaks }: WaveformProps) {
  const root = useRef<HTMLDivElement>(null);
  const slider = useRef<HTMLInputElement>(null);
  const [duration, setDuration] = useState(0);
  const [seconds, setSeconds] = useState(0);

  // Moved directly, so playback doesn't render every bar on every frame.
  function follow() {
    const progress = duration ? audio.currentTime / duration : 0;
    root.current?.style.setProperty("--progress", `${progress * 100}%`);
    if (slider.current) slider.current.value = String(audio.currentTime);
    setSeconds(Math.floor(audio.currentTime));
  }
  useAnimationFrame(playing, follow);
  useEffect(follow, [playing, duration]);

  useEffect(() => {
    const update = () => setDuration(Number.isFinite(audio.duration) ? audio.duration : 0);
    update();
    audio.addEventListener("durationchange", update);
    return () => audio.removeEventListener("durationchange", update);
  }, [audio]);

  return (
    <div ref={root}>
      <div className="relative h-9 rounded-md has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-focus">
        <Bars peaks={peaks} className="text-foreground/20" />
        <Bars
          peaks={peaks}
          className="text-play-active [clip-path:inset(0_calc(100%-var(--progress,0%))_0_0)]"
        />
        <input
          ref={slider}
          type="range"
          aria-label="Seek"
          aria-valuetext={`${formatTime(seconds)} of ${formatTime(duration)}`}
          min={0}
          max={duration || 1}
          step={0.01}
          defaultValue={0}
          disabled={!duration}
          onInput={(event) => {
            audio.currentTime = event.currentTarget.valueAsNumber;
            follow();
          }}
          className="absolute inset-0 m-0 size-full cursor-pointer opacity-0"
        />
      </div>
      <div className="mt-1.5 flex justify-between text-xs text-muted-foreground tabular-nums">
        <span>{formatTime(seconds)}</span>
        <span>{formatTime(duration)}</span>
      </div>
    </div>
  );
}
