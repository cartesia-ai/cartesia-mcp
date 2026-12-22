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

/** How far a value eases toward its target in `dt`. */
const ease = (dt, duration) => 1 - Math.exp(-dt / duration);

/** Moves a row of four bars with a voice until the row leaves the page. */
export function animateVoiceBars(row, readVoiceLevel) {
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const lifts = BARS.map(() => 0);
  let presence = Number(reducedMotion.matches);
  let last = performance.now();

  requestAnimationFrame(function draw(now) {
    if (!row.isConnected) return;
    const dt = Math.min(64, Math.max(0, now - last));
    last = now;
    presence += (1 - presence) * ease(dt, 90);
    const amplitude = Math.min(1, readVoiceLevel() / FULL_VOICE) ** 0.7;
    BARS.forEach(({ reach, swayMs }, i) => {
      let target = amplitude * reach;
      if (!reducedMotion.matches) target *= 0.72 + 0.28 * Math.sin((now / swayMs) * 2 * Math.PI);
      let duration = 140;
      if (target > lifts[i]) duration = 35;
      lifts[i] += (target - lifts[i]) * ease(dt, duration);
      const height = (REST_PX + lifts[i] * (PEAK_PX - REST_PX)) * presence;
      row.children[i].style.height = `${height.toFixed(2)}px`;
    });
    requestAnimationFrame(draw);
  });
  row.addEventListener("animationend", () => row.remove());
}
