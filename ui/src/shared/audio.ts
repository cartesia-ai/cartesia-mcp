import { useEffect, useRef, useState } from "react";

/** Runs `draw` before every repaint while `active`. */
export function useAnimationFrame(active: boolean, draw: () => void) {
  const latest = useRef(draw);
  useEffect(() => {
    latest.current = draw;
  });
  useEffect(() => {
    if (!active) return;
    let frame = requestAnimationFrame(function next() {
      latest.current();
      frame = requestAnimationFrame(next);
    });
    return () => cancelAnimationFrame(frame);
  }, [active]);
}

/** An audio element, and whether it is playing. It stops when the card closes. */
export function useAudio() {
  const [audio] = useState(() => new Audio());
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    const update = () => setPlaying(!audio.paused && !audio.ended);
    const events = ["play", "pause", "ended", "emptied"];
    for (const event of events) audio.addEventListener(event, update);
    return () => {
      for (const event of events) audio.removeEventListener(event, update);
      audio.pause();
    };
  }, [audio]);
  return { audio, playing };
}

/** `1:05` */
export function formatTime(seconds: number) {
  if (!Number.isFinite(seconds) || seconds < 0) return "0:00";
  return `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}
