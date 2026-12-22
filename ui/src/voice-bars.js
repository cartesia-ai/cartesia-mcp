const REST_PX = 5;
const PEAK_PX = 14;
/** The level that fills a bar: the loudest tenth of agent speech sits near 0.3. */
const FULL_VOICE = 0.3;
/** Each bar has its own reach and sway, so the row has a shape and never moves in step. */
const REACH = [0.7, 1, 0.75, 0.5];
const SWAY_MS = [610, 470, 730, 530];

/** Four bars that move with a voice until they leave the page. */
export function createVoiceBars(readLevel) {
  const row = document.createElement("span");
  row.className = "voice";
  row.append(...REACH.map(() => document.createElement("span")));
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const lift = REACH.map(() => 0);
  let presence = Number(reducedMotion.matches);
  let last = performance.now();

  requestAnimationFrame(function draw(now) {
    if (!row.isConnected) return;
    const dt = Math.min(64, Math.max(0, now - last));
    last = now;
    presence += (1 - presence) * (1 - Math.exp(-dt / 90));
    const amplitude = Math.min(1, readLevel() / FULL_VOICE) ** 0.7;
    REACH.forEach((reach, i) => {
      let sway = 1;
      if (!reducedMotion.matches) sway = 0.72 + 0.28 * Math.sin((now / SWAY_MS[i]) * 2 * Math.PI);
      const target = amplitude * reach * sway;
      let easeMs = 140;
      if (target > lift[i]) easeMs = 35;
      lift[i] += (target - lift[i]) * (1 - Math.exp(-dt / easeMs));
      const height = (REST_PX + lift[i] * (PEAK_PX - REST_PX)) * presence;
      row.children[i].style.height = `${height.toFixed(2)}px`;
    });
    requestAnimationFrame(draw);
  });
  return row;
}
