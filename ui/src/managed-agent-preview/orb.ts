import fragmentShader from "./orb.frag.glsl?raw";
import vertexShader from "./orb.vert.glsl?raw";

const LOOP_SECONDS = 26;
const COLOR_COUNT = 5;
const PITCH_MIN_HZ = 60;
const PITCH_MAX_HZ = 400;
/** How strongly the orb reacts to a voice. */
const REACTIVITY = 0.75;
const SILENCE = { level: 0, onset: 0, pitch: 0, brightness: 0.5 };

const clamp = (value: number, min: number, max: number) => Math.min(Math.max(value, min), max);
/** How far a value eases toward its target in `dt`. */
const ease = (dt: number, duration: number) => 1 - Math.exp(-dt / duration);

function readSamples(analyser: AnalyserNode) {
  const samples = new Float32Array(analyser.fftSize);
  analyser.getFloatTimeDomainData(samples);
  return samples;
}

function rms(samples: Float32Array) {
  return Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
}

/** Loudness of the audio an analyser is hearing, in [0, 1]. */
export function readLevel(analyser: AnalyserNode) {
  return rms(readSamples(analyser));
}

/** Pitch by normalized autocorrelation, or undefined when quiet or unvoiced. */
function estimatePitchHz(samples: Float32Array, sampleRate: number) {
  if (rms(samples) < 0.02) return undefined;
  const energyTo = new Float64Array(samples.length + 1);
  let energy = 0;
  samples.forEach((sample, i) => {
    energy += sample * sample;
    energyTo[i + 1] = energy;
  });

  const minLag = Math.floor(sampleRate / PITCH_MAX_HZ);
  const maxLag = Math.min(samples.length - 2, Math.ceil(sampleRate / PITCH_MIN_HZ));
  const matches: number[] = [];
  for (let lag = minLag; lag <= maxLag; lag++) {
    let product = 0;
    for (let i = lag; i < samples.length; i++) {
      product += (samples[i] ?? 0) * (samples[i - lag] ?? 0);
    }
    const norm = Math.sqrt(
      (energyTo[samples.length - lag] ?? 0) * (energy - (energyTo[lag] ?? 0)),
    );
    matches.push(product / (norm || 1));
  }
  const best = Math.max(...matches);
  if (best < 0.5) return undefined;
  // The shortest lag near the peak, or the estimate can drop an octave.
  return sampleRate / (minLag + matches.findIndex((match) => match >= best - 0.01));
}

/** Where the spectrum balances, from dull (0) to sparkling (1). */
function readBrightness(analyser: AnalyserNode) {
  const decibels = new Float32Array(analyser.frequencyBinCount);
  analyser.getFloatFrequencyData(decibels);
  const hzPerBin = analyser.context.sampleRate / analyser.fftSize;
  let weighted = 0;
  let total = 0;
  decibels.forEach((db, i) => {
    if (db < -90) return;
    const magnitude = 10 ** (db / 20);
    weighted += i * hzPerBin * magnitude;
    total += magnitude;
  });
  if (total === 0) return SILENCE.brightness;
  return clamp((weighted / total - 200) / 4800, 0, 1);
}

/**
 * Returns a reader for the speech features that move the orb. Call it once per
 * frame with the analyser hearing the voice, or with nothing for silence.
 */
function createSpeechMeter() {
  const speech = { ...SILENCE, brightness: 0, momentum: 0 };
  let last = performance.now();
  let fast = 0;
  let slow = 0;
  let usualPitchHz: number | undefined;

  function measure(analyser: AnalyserNode, dt: number) {
    const samples = readSamples(analyser);
    const level = rms(samples);
    // A fast average outrunning a slow one marks a syllable's attack.
    fast += (level - fast) * ease(dt, 0.03);
    slow += (level - slow) * ease(dt, 0.35);

    let pitch = 0;
    const pitchHz = estimatePitchHz(samples, analyser.context.sampleRate);
    if (pitchHz) {
      usualPitchHz ??= pitchHz;
      usualPitchHz += (pitchHz - usualPitchHz) * 0.01;
      pitch = clamp(Math.log2(pitchHz / usualPitchHz) * 2.5, -1, 1);
    }
    return {
      // Speech is only a few hundredths loud, so it is boosted to be seen.
      level: Math.min(1, level * 11.05) ** 0.62,
      onset: clamp((fast - slow * 1.1) * 10, 0, 1),
      pitch,
      brightness: readBrightness(analyser),
    };
  }

  return (analyser: AnalyserNode | undefined) => {
    const now = performance.now();
    const dt = clamp((now - last) / 1000, 1e-4, 0.1);
    last = now;
    let heard = SILENCE;
    if (analyser) heard = measure(analyser, dt);

    // Fast attack and slow release, so speech reads as motion, not flicker.
    let levelDuration = 0.18;
    if (heard.level > speech.level) levelDuration = 0.04;
    speech.level += (heard.level - speech.level) * ease(dt, levelDuration);
    speech.pitch += (heard.pitch - speech.pitch) * ease(dt, 0.08);
    speech.brightness += (heard.brightness - speech.brightness) * ease(dt, 0.15);
    speech.onset = Math.max(heard.onset, speech.onset * Math.exp(-dt / 0.09));
    // Momentum outlasts the voice by a couple of seconds.
    speech.momentum = Math.min(1, speech.momentum + speech.level * dt * 1.5) * Math.exp(-dt / 2.2);

    // Settle at exactly zero, so the resting loop repeats without a seam.
    if (speech.level < 0.001) speech.level = 0;
    if (speech.onset < 0.002) speech.onset = 0;
    if (Math.abs(speech.pitch) < 0.002) speech.pitch = 0;
    if (speech.momentum < 0.004) speech.momentum = 0;
    return {
      level: speech.level * REACTIVITY,
      onset: speech.onset * REACTIVITY,
      pitch: speech.pitch * REACTIVITY,
      momentum: speech.momentum * REACTIVITY,
      brightness: speech.brightness,
    };
  };
}

function createProgram(gl: WebGL2RenderingContext) {
  const program = gl.createProgram();
  const addShader = (type: number, source: string) => {
    const shader = gl.createShader(type);
    // Only happens once the context is lost, which redraws the orb when it returns.
    if (!shader) return;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  };
  addShader(gl.VERTEX_SHADER, vertexShader);
  addShader(gl.FRAGMENT_SHADER, fragmentShader);
  gl.linkProgram(program);
  return program;
}

/** How far to turn the orb's green, in degrees, so different agents tend to look different. */
function agentHue(agentId: string) {
  const sum = [...agentId].reduce((total, char) => total + char.charCodeAt(0), 0);
  return ((sum % COLOR_COUNT) * 360) / COLOR_COUNT;
}

/**
 * Draws an agent's orb on `canvas`, moving with the voice heard by the analyser that
 * `getAnalyser` returns, if any, until the returned function is called. Without WebGL the
 * orb is a plain circle.
 */
export function drawOrb(
  canvas: HTMLCanvasElement,
  agentId: string,
  getAnalyser: () => AnalyserNode | undefined,
) {
  const hue = agentHue(agentId);
  const readSpeech = createSpeechMeter();
  const gl = canvas.getContext("webgl2", { antialias: false });
  if (!gl) {
    canvas.style.background = `hsl(${138 + hue} 47% 38%)`;
    canvas.style.borderRadius = "50%";
    return () => {};
  }
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const start = performance.now();
  let program = createProgram(gl);

  let frame = requestAnimationFrame(draw);

  function draw(now: number) {
    if (!gl) return;
    frame = requestAnimationFrame(draw);
    const speech = readSpeech(getAnalyser());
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
    const uniform = (name: string) => gl.getUniformLocation(program, `u_${name}`);
    gl.uniform1f(uniform("size"), size);
    const values = { hue: (hue * Math.PI) / 180, phase, time: (now - start) / 1000, ...speech };
    for (const [name, value] of Object.entries(values)) gl.uniform1f(uniform(name), value);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  const lose = (event: Event) => event.preventDefault();
  const restore = () => {
    program = createProgram(gl);
  };
  canvas.addEventListener("webglcontextlost", lose);
  canvas.addEventListener("webglcontextrestored", restore);
  return () => {
    cancelAnimationFrame(frame);
    canvas.removeEventListener("webglcontextlost", lose);
    canvas.removeEventListener("webglcontextrestored", restore);
  };
}
