import { FRAGMENT_SHADER, VERTEX_SHADER } from "./orb-shader.js";

/** Red, amber, green, teal, blue, purple. The Playground gives an agent the same one. */
const PALETTES = [
  ["#bb5752", "#df948e", "#c7766f"],
  ["#ab6900", "#d1a06b", "#ba8344"],
  ["#348f4f", "#81bb8c", "#5ea26d"],
  ["#008c8c", "#5cbdbd", "#23a3a3"],
  ["#347ec4", "#7eafe2", "#5c94cd"],
  ["#8c64b7", "#b89cd9", "#9f7fc3"],
];
const LOOP_SECONDS = 26;
const AUDIO_REACTIVITY = 0.75;
/** The shader's `u_<name>` settings that every agent shares. */
const STYLE = {
  blobSize: 3.6,
  motion: 0.2,
  turbulence: 0.625,
  wobble: 0.45,
  swirl: 0.5,
  colorBalance: 0.308,
  paletteShift: 0,
  hueRipple: 0,
  contrast: 1.35,
  colorSeparation: 0.6,
  paintEdge: 0.35,
  rimLight: 0.910625,
  specular: 0.05,
  innerLight: 0.16275,
  shading: 0.12,
  curvature: 0.05,
  fishEye: -0.1,
  iridescence: 0,
  dispersion: 0.85,
  grain: 0.85,
  edgeSoftness: 0.0175,
  glow: 0,
};

/** 32-bit FNV-1a. */
function hash(text) {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h = Math.imul(h ^ text.charCodeAt(i), 0x01000193);
  }
  return h >>> 0;
}

/** The first mulberry32 draw for a seed, in [0, 1). */
function random(seed) {
  const a = (seed + 0x6d2b79f5) >>> 0;
  let t = Math.imul(a ^ (a >>> 15), a | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
}

/** What sets one agent's orb apart. Keyed by ID, so renaming an agent keeps its orb. */
export function agentOrb(agentId) {
  return {
    colors: PALETTES[hash(agentId) % PALETTES.length],
    patternSeed: hash(`${agentId}:pattern`) / 2 ** 32,
    lightAngle: random(hash(`${agentId}:light`)) * 2 * Math.PI,
  };
}

function rgb(hex) {
  return [1, 3, 5].map((start) => Number.parseInt(hex.slice(start, start + 2), 16) / 255);
}

function link(gl) {
  const program = gl.createProgram();
  for (const [type, source] of [
    [gl.VERTEX_SHADER, VERTEX_SHADER],
    [gl.FRAGMENT_SHADER, FRAGMENT_SHADER],
  ]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  return gl.getProgramParameter(program, gl.LINK_STATUS) && program;
}

/**
 * Draws an agent's orb on `canvas`, moving with the voice `readSpeech` reports
 * each frame. Without WebGL the orb is a plain circle.
 */
export function drawOrb(canvas, agentId, readSpeech) {
  const { colors, patternSeed, lightAngle } = agentOrb(agentId);
  const gl = canvas.getContext("webgl2", { alpha: true, antialias: false });
  let program = gl && link(gl);
  if (!program) {
    canvas.style.background = colors[0];
    canvas.style.borderRadius = "50%";
    return;
  }
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const speech = { level: 0, onset: 0, pitch: 0, brightness: 0, momentum: 0 };
  let last = performance.now();
  let time = 0;

  function follow(dt) {
    const raw = readSpeech();
    const ease = (key, seconds) => {
      speech[key] += (raw[key] - speech[key]) * (1 - Math.exp(-dt / seconds));
    };
    // Fast attack and slow release, so speech reads as motion, not flicker.
    let levelSeconds = 0.18;
    if (raw.level > speech.level) levelSeconds = 0.04;
    ease("level", levelSeconds);
    ease("pitch", 0.08);
    ease("brightness", 0.15);
    speech.onset = Math.max(raw.onset, speech.onset * Math.exp(-dt / 0.09));
    speech.momentum = Math.min(1, speech.momentum + speech.level * dt * 1.5) * Math.exp(-dt / 2.2);
    // Settle at exactly zero, so the resting loop repeats without a seam.
    if (speech.level < 0.001) speech.level = 0;
    if (speech.onset < 0.002) speech.onset = 0;
    if (Math.abs(speech.pitch) < 0.002) speech.pitch = 0;
    if (speech.momentum < 0.004) speech.momentum = 0;
  }

  function draw(now) {
    requestAnimationFrame(draw);
    if (gl.isContextLost()) return;
    const dt = Math.min(Math.max(now - last, 0) / 1000, 0.1);
    last = now;
    time += dt;
    follow(dt);

    const scale = Math.min(devicePixelRatio, 2);
    const width = Math.round(canvas.clientWidth * scale);
    const height = Math.round(canvas.clientHeight * scale);
    // Hidden behind the microphone card.
    if (!width) return;
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    let phase = (now / 1000 / LOOP_SECONDS) % 1;
    if (reducedMotion.matches) phase = 0;

    gl.viewport(0, 0, width, height);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.useProgram(program);
    const at = (name) => gl.getUniformLocation(program, `u_${name}`);
    gl.uniform2f(at("resolution"), width, height);
    gl.uniform1f(at("phase"), phase);
    gl.uniform1f(at("time"), time);
    gl.uniform2f(at("lightDir"), Math.cos(lightAngle), Math.sin(lightAngle));
    gl.uniform1f(at("audio"), speech.level * AUDIO_REACTIVITY);
    gl.uniform1f(at("audioOnset"), speech.onset * AUDIO_REACTIVITY);
    gl.uniform1f(at("audioPitch"), speech.pitch * AUDIO_REACTIVITY);
    gl.uniform1f(at("audioBright"), speech.brightness);
    gl.uniform1f(at("audioMomentum"), speech.momentum * AUDIO_REACTIVITY);
    gl.uniform3fv(at("colors"), colors.flatMap(rgb));
    gl.uniform1i(at("colorCount"), colors.length);
    gl.uniform1f(at("patternSeed"), patternSeed);
    for (const [name, value] of Object.entries(STYLE)) gl.uniform1f(at(name), value);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  canvas.addEventListener("webglcontextlost", (event) => event.preventDefault());
  canvas.addEventListener("webglcontextrestored", () => {
    program = link(gl);
  });
  requestAnimationFrame(draw);
}
