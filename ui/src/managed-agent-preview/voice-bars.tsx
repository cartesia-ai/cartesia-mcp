import clsx from "clsx";
import { useRef, useState } from "react";

import { useAnimationFrame } from "../shared/audio.ts";

const REST_PX = 5;
const PEAK_PX = 14;
/** The level that fills a bar: the loudest tenth of agent speech sits near 0.3. */
const FULL_VOICE = 0.3;
/** Each bar has its own reach and sway, so the row has a shape and never moves in step. */
const BARS = [
  { reach: 0.7, swayMs: 610 },
  { reach: 1, swayMs: 470 },
  { reach: 0.75, swayMs: 730 },
  { reach: 0.5, swayMs: 530 },
];

const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
/** How far a value eases toward its target in `dt`. */
const ease = (dt: number, duration: number) => 1 - Math.exp(-dt / duration);

type VoiceBarsProps = { leaving: boolean; isUser: boolean; readLevel: () => number };

/** Four bars that move with a voice, and fade out once `leaving`. */
export function VoiceBars({ leaving, isUser, readLevel }: VoiceBarsProps) {
  // A turn that had already ended when it appeared never shows bars.
  const [visible, setVisible] = useState(!leaving);
  const row = useRef<HTMLSpanElement>(null);
  const motion = useRef({ lifts: BARS.map(() => 0), presence: 0, last: performance.now() });

  useAnimationFrame(visible, () => {
    const now = performance.now();
    const state = motion.current;
    const dt = Math.min(64, now - state.last);
    state.last = now;
    state.presence += (1 - state.presence) * (reducedMotion.matches ? 1 : ease(dt, 90));
    const amplitude = Math.min(1, readLevel() / FULL_VOICE) ** 0.7;
    BARS.forEach(({ reach, swayMs }, i) => {
      const lift = state.lifts[i] ?? 0;
      let target = amplitude * reach;
      if (!reducedMotion.matches) target *= 0.72 + 0.28 * Math.sin((now / swayMs) * 2 * Math.PI);
      const next = lift + (target - lift) * ease(dt, target > lift ? 35 : 140);
      state.lifts[i] = next;
      const bar = row.current?.children[i];
      const height = (REST_PX + next * (PEAK_PX - REST_PX)) * state.presence;
      if (bar instanceof HTMLElement) bar.style.height = `${height.toFixed(2)}px`;
    });
  });

  if (!visible) return null;
  return (
    <span
      ref={row}
      onTransitionEnd={() => leaving && setVisible(false)}
      className={clsx(
        "flex h-4 shrink-0 items-center gap-[3px] transition-opacity duration-200",
        leaving && "opacity-0",
        isUser && "flex-row-reverse text-success",
      )}
    >
      {BARS.map(({ swayMs }) => (
        <span key={swayMs} className="h-[5px] w-[3px] rounded-full bg-current" />
      ))}
    </span>
  );
}
