import { App } from "@modelcontextprotocol/ext-apps/app-with-deps";

import { applyThemeFromHostContext } from "./theme.js";
import {
  activeWordIndex,
  alignTimings,
  localeLabel,
  modelLabel,
  sampleRateLabel,
  tokenize,
} from "./words.js";

const PLAY_PATH = "M8 5.5v13l11-6.5-11-6.5z";
const PAUSE_PATH = "M7 5.5h3.4v13H7v-13zm6.6 0H17v13h-3.4v-13z";
const DEFAULT_MODEL = "sonic-latest";
const DEFAULT_SAMPLE_RATE = 44100;
const SAMPLE_RATES = [8000, 16000, 22050, 24000, 44100, 48000];
const EMOTIONS = ["", "neutral", "content", "excited", "sad", "angry", "scared"];
const GENDERS = { masculine: "Male", feminine: "Female", gender_neutral: "Neutral" };

const byId = (id) => document.getElementById(id);
const els = {
  card: byId("card"),
  playBtn: byId("playBtn"),
  playGlyph: byId("playGlyph"),
  voiceName: byId("voiceName"),
  subtitle: byId("subtitle"),
  localeSelect: byId("localeSelect"),
  copyId: byId("copyId"),
  voiceId: byId("voiceId"),
  transcript: byId("transcript"),
  editor: byId("editor"),
  progress: byId("progress"),
  progressFill: byId("progressFill"),
  modeSelect: byId("modeSelect"),
  timingBadge: byId("timingBadge"),
  timeLabel: byId("timeLabel"),
  generateInline: byId("generateInline"),
  note: byId("note"),
  drawer: byId("drawer"),
  drawerToggle: byId("drawerToggle"),
  controls: byId("controls"),
  controlsSummary: byId("controlsSummary"),
  modelSelect: byId("modelSelect"),
  sampleRateSelect: byId("sampleRateSelect"),
  normalizationSelect: byId("normalizationSelect"),
  speedInput: byId("speedInput"),
  speedValue: byId("speedValue"),
  volumeInput: byId("volumeInput"),
  volumeValue: byId("volumeValue"),
  emotionSelect: byId("emotionSelect"),
  dictSelect: byId("dictSelect"),
  resetControls: byId("resetControls"),
  generateBtn: byId("generateBtn"),
  metadata: byId("metadata"),
  toast: byId("toast"),
};

/** @type {Record<string, any> | null} */
let voice = null;
let voiceId = "";
/** "default" plays the stored preview; "custom" speaks the user's own text. */
let mode = "default";
let editing = false;
let busy = false;
let catalogsLoaded = false;

/**
 * A playable clip and its word timing.
 * @typedef {{ src: string, transcript: string, stamps: {word:string,start:number,end:number}[], source: string }} Clip
 */
/** @type {{ default: Clip | null, custom: Clip | null }} */
const clips = { default: null, custom: null };
/** @type {Clip | null} */
let loaded = null;
/** @type {{ el: HTMLElement, start: number, end: number }[]} */
let wordEls = [];
let activeIndex = -1;
let exactTiming = false;
let raf = 0;

const audio = new Audio();
audio.preload = "auto";

// ---------- small helpers ----------

function formatTime(sec) {
  if (!Number.isFinite(sec) || sec < 0) return "0:00";
  return `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
}

function setNote(text, isError = false) {
  els.note.textContent = text ?? "";
  els.note.hidden = !text;
  els.note.classList.toggle("error", Boolean(text) && isError);
}

let toastTimer = 0;
function toast(text) {
  els.toast.textContent = text;
  els.toast.classList.add("show");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => els.toast.classList.remove("show"), 1600);
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Some sandboxes block the async clipboard API but still allow a user-gesture copy.
    const field = document.createElement("textarea");
    field.value = text;
    field.style.position = "fixed";
    field.style.opacity = "0";
    document.body.appendChild(field);
    field.select();
    const copied = document.execCommand("copy");
    field.remove();
    return copied;
  }
}

function structured(result) {
  if (result?.structuredContent && typeof result.structuredContent === "object") {
    const sc = result.structuredContent;
    return sc.result && typeof sc.result === "object" && !Array.isArray(sc.result) ? sc.result : sc;
  }
  const text = result?.content?.find?.((c) => c.type === "text")?.text;
  try {
    return text ? JSON.parse(text) : null;
  } catch {
    return null;
  }
}

function errorText(result, fallback) {
  const text = result?.content?.find?.((c) => c.type === "text")?.text;
  return typeof text === "string" && text.trim() ? text.trim().slice(0, 240) : fallback;
}

async function callTool(name, args) {
  const result = await app.callServerTool({ name, arguments: args });
  if (result?.isError) throw new Error(errorText(result, `${name} failed`));
  return structured(result);
}

// ---------- playback state ----------

function setPlayState({ playing = false, loading = false } = {}) {
  els.playGlyph.querySelector("path").setAttribute("d", playing ? PAUSE_PATH : PLAY_PATH);
  els.playBtn.classList.toggle("is-loading", loading);
  els.playBtn.setAttribute("aria-label", loading ? "Loading" : playing ? "Pause" : "Play preview");
}

function setBusy(next, button) {
  busy = next;
  for (const btn of [els.generateBtn, els.generateInline]) {
    const active = next && btn === button;
    btn.disabled = next;
    btn.querySelector(".spinner").hidden = !active;
    btn.querySelector(".label").textContent = active ? "Generating…" : btn === els.generateInline && !editing && mode === "custom" ? "Edit" : "Generate";
  }
  els.card.setAttribute("aria-busy", String(next));
}

function clipDuration() {
  return Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 0;
}

function paintProgress() {
  const duration = clipDuration();
  const t = audio.currentTime || 0;
  els.progressFill.style.width = duration ? `${(t / duration) * 100}%` : "0";
  els.progress.setAttribute("aria-valuenow", String(duration ? Math.round((t / duration) * 100) : 0));
  els.timeLabel.textContent = duration ? `${formatTime(t)} / ${formatTime(duration)}` : "";
}

function highlight(time) {
  const timings = wordEls;
  const next = timings.length ? activeWordIndex(timings, time) : -1;
  if (next === activeIndex) return;
  for (let i = 0; i < timings.length; i++) {
    timings[i].el.classList.toggle("active", i === next);
    timings[i].el.classList.toggle("spoken", i < next);
  }
  activeIndex = next;
}

function tick() {
  highlight(audio.currentTime);
  paintProgress();
  raf = audio.paused ? 0 : requestAnimationFrame(tick);
}

function stopRaf() {
  if (raf) cancelAnimationFrame(raf);
  raf = 0;
}

// ---------- transcript rendering ----------

function renderPlaceholder(text) {
  els.transcript.classList.add("placeholder");
  els.transcript.classList.remove("playing");
  els.transcript.textContent = text;
  wordEls = [];
  activeIndex = -1;
  els.timingBadge.hidden = true;
}

/** Build clickable word spans and line their timing up with the clip. */
function renderWords() {
  const clip = loaded;
  if (!clip || !clip.transcript) {
    renderPlaceholder(
      clip ? "Transcript unavailable for this clip." : "Press play to hear this voice.",
    );
    return;
  }
  const tokens = tokenize(clip.transcript);
  const frag = document.createDocumentFragment();
  const spans = [];
  for (const token of tokens) {
    if (!token.isWord) {
      frag.appendChild(document.createTextNode(token.text));
      continue;
    }
    const span = document.createElement("span");
    span.className = "word";
    span.textContent = token.text;
    span.dataset.index = String(spans.length);
    frag.appendChild(span);
    spans.push(span);
  }
  els.transcript.replaceChildren(frag);
  els.transcript.classList.remove("placeholder");
  retime(spans);
}

/** Timing needs the clip's duration for the estimate, so redo it once metadata loads. */
function retime(spans = wordEls.map((w) => w.el)) {
  if (!loaded) return;
  const words = spans.map((s) => s.textContent ?? "");
  const { timings, exact } = alignTimings(words, loaded.stamps, clipDuration());
  exactTiming = exact;
  wordEls = spans.map((el, i) => ({
    el,
    start: timings[i]?.start ?? Number.POSITIVE_INFINITY,
    end: timings[i]?.end ?? Number.POSITIVE_INFINITY,
  }));
  activeIndex = -2;
  highlight(audio.currentTime || 0);
  els.timingBadge.hidden = !spans.length || (!exact && !clipDuration());
  els.timingBadge.textContent = exact ? "word timestamps" : "estimated timing";
  els.timingBadge.title = exact
    ? "Highlighting follows Cartesia word-level timestamps."
    : "No timestamps for this clip, so timing is estimated from word length.";
}

function loadClip(clip) {
  stopRaf();
  audio.pause();
  loaded = clip;
  audio.src = clip.src;
  audio.currentTime = 0;
  els.progress.hidden = false;
  editing = false;
  syncModeUi();
  renderWords();
  paintProgress();
}

async function playLoaded(from) {
  if (typeof from === "number") audio.currentTime = from;
  try {
    await audio.play();
  } catch {
    setPlayState({ playing: false });
    setNote("Press play again to start audio.");
  }
}

// ---------- fetching audio ----------

function currentControls() {
  const args = {
    model_id: els.modelSelect.value || DEFAULT_MODEL,
    sample_rate: Number(els.sampleRateSelect.value) || DEFAULT_SAMPLE_RATE,
    normalization: els.normalizationSelect.value || "auto",
  };
  const speed = Number(els.speedInput.value);
  const volume = Number(els.volumeInput.value);
  if (Math.abs(speed - 1) > 1e-6) args.speed = speed;
  if (Math.abs(volume - 1) > 1e-6) args.volume = volume;
  if (els.emotionSelect.value) args.emotion = els.emotionSelect.value;
  if (els.dictSelect.value) args.pronunciation_dict_id = els.dictSelect.value;
  if (els.localeSelect.value) args.locale = els.localeSelect.value;
  return args;
}

function clipFrom(payload, fallbackTranscript) {
  if (!payload?.audio_base64) throw new Error("No audio came back");
  const mime = payload.mime_type || "audio/wav";
  return {
    // A data URL plays inside the sandbox with no network access and never expires.
    src: `data:${mime};base64,${payload.audio_base64}`,
    transcript: typeof payload.transcript === "string" ? payload.transcript : fallbackTranscript ?? "",
    stamps: Array.isArray(payload.words) ? payload.words : [],
    source: payload.source || "generated",
  };
}

function sampleLine() {
  const name = (voice?.name || "").trim();
  return name
    ? `Hi, I'm ${name}. Here's a quick preview of how I sound.`
    : "Hi there. Here's a quick preview of how I sound.";
}

async function generate(text, button) {
  const transcript = String(text ?? "").trim();
  if (!transcript) {
    setNote("Type something for the voice to say.", true);
    els.editor.focus();
    return null;
  }
  setNote("");
  setBusy(true, button);
  setPlayState({ loading: true });
  try {
    const payload = await callTool("preview_voice", {
      voice_id: voiceId,
      transcript,
      ...currentControls(),
    });
    return clipFrom(payload, transcript);
  } catch (err) {
    setNote(err?.message || "Generation failed.", true);
    return null;
  } finally {
    setBusy(false);
    setPlayState({ playing: !audio.paused });
  }
}

async function fetchDefaultPreview() {
  setBusy(true, null);
  setPlayState({ loading: true });
  try {
    return clipFrom(await callTool("preview_voice", { voice_id: voiceId }));
  } catch {
    return null;
  } finally {
    setBusy(false);
    setPlayState({ playing: false });
  }
}

// ---------- actions ----------

async function onPlay() {
  if (busy || !voiceId) return;
  if (loaded && audio.src) {
    if (audio.paused) {
      await playLoaded(audio.ended ? 0 : undefined);
    } else {
      audio.pause();
    }
    return;
  }
  if (mode === "custom") {
    await onGenerate(els.generateInline);
    return;
  }
  let clip = clips.default || (await fetchDefaultPreview());
  if (!clip) {
    // No stored preview: a short generated line still lets the user hear the voice.
    clip = await generate(sampleLine(), null);
    if (clip) setNote("This voice has no stored preview, so a sample line was generated.");
  }
  if (!clip) return;
  clips.default = clip;
  loadClip(clip);
  await playLoaded(0);
}

async function onGenerate(button) {
  if (busy) return;
  let text;
  if (mode === "custom") {
    text = els.editor.value;
  } else {
    // Regenerate what the default preview says, with the chosen controls.
    text = clips.default?.transcript || sampleLine();
  }
  const clip = await generate(text, button);
  if (!clip) return;
  clips[mode] = clip;
  loadClip(clip);
  await playLoaded(0);
}

function syncModeUi() {
  const custom = mode === "custom";
  const showEditor = custom && (editing || !clips.custom);
  els.editor.hidden = !showEditor;
  els.transcript.hidden = showEditor;
  els.progress.hidden = showEditor || !loaded;
  els.generateInline.hidden = !custom;
  els.generateInline.querySelector(".label").textContent = showEditor ? "Generate" : "Edit";
  els.modeSelect.value = mode;
}

function setMode(next) {
  if (next === mode) return;
  stopRaf();
  audio.pause();
  mode = next;
  setNote("");
  const clip = clips[mode];
  if (clip) {
    loadClip(clip);
  } else {
    loaded = null;
    audio.removeAttribute("src");
    audio.load();
    editing = mode === "custom";
    renderWords();
    paintProgress();
    syncModeUi();
    if (mode === "custom") {
      if (!els.editor.value) els.editor.value = clips.default?.transcript || sampleLine();
      els.editor.focus();
      els.editor.select();
    }
  }
}

// ---------- controls drawer ----------

function updateSummary() {
  els.speedValue.textContent = `${Number(els.speedInput.value).toFixed(2).replace(/0$/, "")}x`;
  els.volumeValue.textContent = `${Number(els.volumeInput.value).toFixed(2).replace(/0$/, "")}x`;
  const parts = [
    els.modelSelect.value || DEFAULT_MODEL,
    sampleRateLabel(Number(els.sampleRateSelect.value) || DEFAULT_SAMPLE_RATE),
    els.speedValue.textContent,
  ];
  if (els.emotionSelect.value) parts.push(els.emotionSelect.value);
  els.controlsSummary.textContent = parts.join(" · ");
}

function option(value, label, selected = false) {
  const opt = document.createElement("option");
  opt.value = value;
  opt.textContent = label;
  opt.selected = selected;
  return opt;
}

function initStaticControls() {
  els.modelSelect.replaceChildren(option(DEFAULT_MODEL, modelLabel(DEFAULT_MODEL), true));
  els.sampleRateSelect.replaceChildren(
    ...SAMPLE_RATES.map((rate) => option(String(rate), sampleRateLabel(rate), rate === DEFAULT_SAMPLE_RATE)),
  );
  els.emotionSelect.replaceChildren(
    ...EMOTIONS.map((e) => option(e, e ? e[0].toUpperCase() + e.slice(1) : "Default")),
  );
  updateSummary();
}

function resetControls() {
  els.modelSelect.value = DEFAULT_MODEL;
  els.sampleRateSelect.value = String(DEFAULT_SAMPLE_RATE);
  els.normalizationSelect.value = "auto";
  els.speedInput.value = "1";
  els.volumeInput.value = "1";
  els.emotionSelect.value = "";
  els.dictSelect.value = "";
  updateSummary();
}

/** Models and dictionaries come from the account, so load them once the drawer opens. */
async function loadCatalogs() {
  if (catalogsLoaded) return;
  catalogsLoaded = true;
  const [models, dicts] = await Promise.allSettled([
    callTool("list_models", { capability: "tts" }),
    callTool("list_pronunciation_dicts", { limit: 100 }),
  ]);
  if (models.status === "fulfilled" && Array.isArray(models.value?.data)) {
    const ids = models.value.data
      .filter((m) => m?.capability === "tts" && typeof m.id === "string")
      .map((m) => m.id);
    const current = els.modelSelect.value;
    const all = [DEFAULT_MODEL, ...ids.filter((id) => id !== DEFAULT_MODEL)];
    els.modelSelect.replaceChildren(...all.map((id) => option(id, modelLabel(id), id === current)));
  }
  if (dicts.status === "fulfilled" && Array.isArray(dicts.value?.data)) {
    const current = els.dictSelect.value;
    els.dictSelect.replaceChildren(
      option("", "None", !current),
      ...dicts.value.data
        .filter((d) => typeof d?.id === "string")
        .map((d) => option(d.id, d.name || d.id, d.id === current)),
    );
  }
  updateSummary();
}

// ---------- voice rendering ----------

function voiceLocales(v) {
  const list = Array.isArray(v?.locales) ? v.locales : [];
  const tags = list
    .map((l) => (typeof l === "string" ? l : l?.locale))
    .filter((l) => typeof l === "string" && l);
  if (!tags.length && typeof v?.language === "string") tags.push(v.language);
  return [...new Set(tags)];
}

function renderMetadata(v) {
  const rows = [];
  const add = (label, node) => rows.push([label, node]);
  const text = (s, cls) => {
    const el = document.createElement("span");
    if (cls) el.className = cls;
    el.textContent = s;
    return el;
  };

  if (typeof v.description === "string" && v.description.trim()) {
    add("Description", text(v.description.trim(), "description"));
  }
  const locales = voiceLocales(v);
  if (locales.length) {
    const wrap = document.createElement("div");
    wrap.className = "pills";
    if (locales.length > 2) {
      const count = document.createElement("button");
      count.type = "button";
      count.className = "count";
      count.textContent = `${locales.length} languages`;
      count.setAttribute("aria-expanded", "false");
      count.addEventListener("click", () => {
        wrap.replaceChildren(...locales.map((l) => text(localeLabel(l), "pill")));
      });
      wrap.append(count);
    } else {
      wrap.append(...locales.map((l) => text(localeLabel(l), "pill")));
    }
    add("Languages", wrap);
  }
  const age = v.age ?? v.age_group;
  if (age != null && String(age).trim()) add("Age", text(String(age)));
  const useCases = Array.isArray(v.use_cases) ? v.use_cases : Array.isArray(v.tags) ? v.tags : [];
  if (useCases.length) {
    const wrap = document.createElement("div");
    wrap.className = "pills";
    wrap.append(...useCases.filter((u) => typeof u === "string").map((u) => text(u, "pill")));
    add("Use cases", wrap);
  }

  const frag = document.createDocumentFragment();
  for (const [label, node] of rows) {
    const dt = document.createElement("dt");
    dt.textContent = label;
    const dd = document.createElement("dd");
    dd.append(node);
    frag.append(dt, dd);
  }
  els.metadata.replaceChildren(frag);
  els.metadata.hidden = rows.length === 0;
}

function renderVoiceId(id) {
  voiceId = id;
  els.voiceId.textContent = id;
  els.copyId.title = `Copy voice ID ${id}`;
  els.copyId.hidden = !id;
  els.playBtn.disabled = busy || !id;
}

function renderVoice(v) {
  voice = v;
  if (typeof v.id === "string") renderVoiceId(v.id);
  els.voiceName.textContent = (v.name || "Voice").trim();
  els.voiceName.classList.remove("skeleton");

  const sub = [];
  if (typeof v.tagline === "string" && v.tagline.trim()) sub.push(v.tagline.trim());
  if (v.gender && GENDERS[v.gender]) sub.push(GENDERS[v.gender]);
  els.subtitle.textContent = sub.join(" · ");
  els.subtitle.hidden = !sub.length;

  const locales = voiceLocales(v);
  const native = Array.isArray(v.locales) ? v.locales.find((l) => l?.is_native)?.locale : null;
  els.localeSelect.replaceChildren(
    ...locales.map((l) => option(l, localeLabel(l), l === (native || locales[0]))),
  );
  els.localeSelect.hidden = locales.length === 0;
  els.localeSelect.disabled = locales.length < 2;

  renderMetadata(v);
  els.card.setAttribute("aria-busy", "false");
}

// ---------- events ----------

els.playBtn.addEventListener("click", onPlay);
els.generateBtn.addEventListener("click", () => onGenerate(els.generateBtn));
els.generateInline.addEventListener("click", () => {
  if (!els.editor.hidden) {
    onGenerate(els.generateInline);
  } else {
    audio.pause();
    editing = true;
    if (clips.custom) els.editor.value = clips.custom.transcript;
    syncModeUi();
    els.editor.focus();
  }
});
els.editor.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
    e.preventDefault();
    onGenerate(els.generateInline);
  }
});
els.modeSelect.addEventListener("change", () => setMode(els.modeSelect.value));

els.transcript.addEventListener("click", (e) => {
  const span = e.target instanceof Element ? e.target.closest(".word") : null;
  if (!span || !loaded) return;
  const word = wordEls[Number(span.dataset.index)];
  if (!word || !Number.isFinite(word.start)) return;
  audio.currentTime = word.start;
  activeIndex = -2;
  highlight(word.start + 0.001);
  paintProgress();
  if (audio.paused) playLoaded();
});

function seekFromEvent(e) {
  const rect = els.progress.getBoundingClientRect();
  const duration = clipDuration();
  if (!rect.width || !duration) return;
  audio.currentTime = (Math.min(Math.max(0, e.clientX - rect.left), rect.width) / rect.width) * duration;
  highlight(audio.currentTime);
  paintProgress();
}
els.progress.addEventListener("click", seekFromEvent);
els.progress.addEventListener("keydown", (e) => {
  const duration = clipDuration();
  if (!duration) return;
  if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
    e.preventDefault();
    audio.currentTime = Math.min(duration, Math.max(0, audio.currentTime + (e.key === "ArrowRight" ? 1 : -1)));
    highlight(audio.currentTime);
    paintProgress();
  }
});

els.copyId.addEventListener("click", async () => {
  if (!voiceId) return;
  toast((await copyText(voiceId)) ? "Voice ID copied" : "Couldn't copy the voice ID");
});

els.drawerToggle.addEventListener("click", () => {
  const open = !els.drawer.classList.contains("open");
  els.drawer.classList.toggle("open", open);
  els.controls.hidden = !open;
  els.drawerToggle.setAttribute("aria-expanded", String(open));
  if (open) loadCatalogs();
});
for (const input of [
  els.modelSelect,
  els.sampleRateSelect,
  els.normalizationSelect,
  els.speedInput,
  els.volumeInput,
  els.emotionSelect,
  els.dictSelect,
]) {
  input.addEventListener("input", updateSummary);
}
els.resetControls.addEventListener("click", resetControls);

audio.addEventListener("play", () => {
  setPlayState({ playing: true });
  els.transcript.classList.add("playing");
  stopRaf();
  raf = requestAnimationFrame(tick);
});
audio.addEventListener("pause", () => {
  setPlayState({ playing: false });
  stopRaf();
  paintProgress();
});
audio.addEventListener("ended", () => {
  setPlayState({ playing: false });
  stopRaf();
  els.transcript.classList.remove("playing");
  activeIndex = -2;
  highlight(Number.POSITIVE_INFINITY);
  for (const w of wordEls) w.el.classList.remove("active");
  paintProgress();
});
audio.addEventListener("loadedmetadata", () => {
  retime();
  paintProgress();
});
audio.addEventListener("error", () => {
  if (!audio.getAttribute("src")) return;
  setPlayState({ playing: false });
  setNote("Couldn't play this clip.", true);
});

// ---------- host ----------

initStaticControls();

const app = new App({ name: "Cartesia Voice Preview", version: "1.0.0" });
app.ontoolinput = (params) => {
  const id = params?.arguments?.voice_id;
  if (typeof id === "string" && id && !voiceId) renderVoiceId(id);
};
app.ontoolresult = (params) => {
  if (params?.isError) {
    els.voiceName.textContent = "Voice not found";
    els.voiceName.classList.remove("skeleton");
    els.playBtn.disabled = true;
    setNote(errorText(params, "get_voice failed"), true);
    return;
  }
  const payload = structured(params);
  const v = payload?.voice && typeof payload.voice === "object" ? payload.voice : payload;
  if (v && typeof v === "object") renderVoice(v);
};
app.addEventListener("hostcontextchanged", (ctx) => {
  applyThemeFromHostContext(ctx, { prefersDark: true });
});
// The palette is dark-first; follow the host once the handshake says otherwise.
applyThemeFromHostContext(null, { prefersDark: true });
await app.connect();
applyThemeFromHostContext(app.getHostContext(), { prefersDark: true });
