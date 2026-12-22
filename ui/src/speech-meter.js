const PITCH_MIN_HZ = 60;
const PITCH_MAX_HZ = 400;

/** Loudness (RMS) of the audio an analyser is hearing, in [0, 1]. */
export function readLevel(analyser) {
  const samples = new Float32Array(analyser.fftSize);
  analyser.getFloatTimeDomainData(samples);
  return Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
}

/** Pitch by normalized autocorrelation, or undefined when quiet or unvoiced. */
export function estimatePitchHz(samples, sampleRate) {
  const energyTo = new Float64Array(samples.length + 1);
  samples.forEach((sample, i) => {
    energyTo[i + 1] = energyTo[i] + sample * sample;
  });
  const energy = energyTo[samples.length];
  if (Math.sqrt(energy / samples.length) < 0.02) return undefined;

  const minLag = Math.floor(sampleRate / PITCH_MAX_HZ);
  const maxLag = Math.min(samples.length - 2, Math.ceil(sampleRate / PITCH_MIN_HZ));
  const matches = [];
  for (let lag = minLag; lag <= maxLag; lag++) {
    let product = 0;
    for (let i = lag; i < samples.length; i++) product += samples[i] * samples[i - lag];
    const norm = Math.sqrt(energyTo[samples.length - lag] * (energy - energyTo[lag]));
    matches.push(product / (norm || 1));
  }
  const best = Math.max(...matches);
  if (best < 0.5) return undefined;
  // The shortest lag near the peak, or the estimate can drop an octave.
  return sampleRate / (minLag + matches.findIndex((match) => match >= best - 0.01));
}

/** Where the spectrum balances, from dull (0) to sparkling (1). */
function readBrightness(analyser) {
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
  if (total === 0) return 0.5;
  return Math.min(Math.max((weighted / total - 200) / 4800, 0), 1);
}

/** Returns a reader, called once per frame, for the speech features that move the orb. */
export function createSpeechMeter() {
  let last = performance.now();
  let fast = 0;
  let slow = 0;
  let usualPitchHz;

  return (analyser) => {
    const now = performance.now();
    const dt = Math.min(Math.max((now - last) / 1000, 1e-4), 0.1);
    last = now;
    const level = readLevel(analyser);

    // A fast average outrunning a slow one marks a syllable's attack.
    fast += (level - fast) * (1 - Math.exp(-dt / 0.03));
    slow += (level - slow) * (1 - Math.exp(-dt / 0.35));
    const onset = Math.min(Math.max((fast - slow * 1.1) * 10, 0), 1);

    const samples = new Float32Array(analyser.fftSize);
    analyser.getFloatTimeDomainData(samples);
    const pitchHz = estimatePitchHz(samples, analyser.context.sampleRate);
    let pitch = 0;
    if (pitchHz) {
      usualPitchHz ??= pitchHz;
      usualPitchHz += (pitchHz - usualPitchHz) * 0.01;
      pitch = Math.min(Math.max(Math.log2(pitchHz / usualPitchHz) * 2.5, -1), 1);
    }
    return {
      // Speech is only a few hundredths loud, so it is boosted to be seen.
      level: Math.min(1, level * 11.05) ** 0.62,
      onset,
      pitch,
      brightness: readBrightness(analyser),
    };
  };
}
