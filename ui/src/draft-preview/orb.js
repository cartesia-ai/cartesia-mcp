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
function agentOrb(agentId) {
  return {
    colors: PALETTES[hash(agentId) % PALETTES.length],
    patternSeed: hash(`${agentId}:pattern`) / 2 ** 32,
    lightAngle: random(hash(`${agentId}:light`)) * 2 * Math.PI,
  };
}

function rgb(hex) {
  return [1, 3, 5].map((start) => Number.parseInt(hex.slice(start, start + 2), 16) / 255);
}

function createProgram(gl) {
  const program = gl.createProgram();
  const addShader = (type, source) => {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  };
  addShader(gl.VERTEX_SHADER, VERTEX_SHADER);
  addShader(gl.FRAGMENT_SHADER, FRAGMENT_SHADER);
  gl.linkProgram(program);
  return program;
}

/**
 * Draws an agent's orb on `canvas`, moving with the voice `readSpeech` reports
 * each frame. Without WebGL the orb is a plain circle.
 */
export function drawOrb(canvas, agentId, readSpeech) {
  const { colors, patternSeed, lightAngle } = agentOrb(agentId);
  const gl = canvas.getContext("webgl2", { antialias: false });
  if (!gl) {
    canvas.style.background = colors[0];
    canvas.style.borderRadius = "50%";
    return;
  }
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const start = performance.now();
  let program = createProgram(gl);

  function draw(now) {
    requestAnimationFrame(draw);
    const speech = readSpeech();
    // The canvas has no size while the microphone card is up.
    if (gl.isContextLost() || !canvas.clientWidth) return;

    const scale = Math.min(devicePixelRatio, 2);
    const size = Math.round(canvas.clientWidth * scale);
    if (canvas.width !== size) {
      canvas.width = size;
      canvas.height = size;
    }
    let phase = (now / 1000 / LOOP_SECONDS) % 1;
    if (reducedMotion.matches) phase = 0;

    gl.viewport(0, 0, size, size);
    gl.useProgram(program);
    const uniform = (name) => gl.getUniformLocation(program, `u_${name}`);
    gl.uniform1f(uniform("size"), size);
    gl.uniform3fv(uniform("colors"), colors.flatMap(rgb));
    gl.uniform2f(uniform("lightDir"), Math.cos(lightAngle), Math.sin(lightAngle));
    const values = { phase, patternSeed, time: (now - start) / 1000, ...speech };
    for (const [name, value] of Object.entries(values)) gl.uniform1f(uniform(name), value);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  canvas.addEventListener("webglcontextlost", (event) => event.preventDefault());
  canvas.addEventListener("webglcontextrestored", () => {
    program = createProgram(gl);
  });
  requestAnimationFrame(draw);
}
