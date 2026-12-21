import { App } from "@modelcontextprotocol/ext-apps/app-with-deps";

import { applyThemeFromHostContext } from "./theme.js";
import {
  activeWordIndex,
  localeFlag,
  localeLabel,
  titleCase,
  shareUrl,
  timedTokens,
  voiceLocales,
} from "./words.js";

const PLAY_PATH = "M8.5 6v12l9.5-6-9.5-6z";
const PAUSE_PATH = "M7.5 5.5h3v13h-3zm6 0h3v13h-3z";
const GENDERS = { masculine: "Male", feminine: "Female", gender_neutral: "Neutral" };
const COPY_ICON =
  '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="5" y="5" width="8.5" height="8.5" rx="1.6"/><path d="M10.5 3.2V3a1.5 1.5 0 0 0-1.5-1.5H3A1.5 1.5 0 0 0 1.5 3v6A1.5 1.5 0 0 0 3 10.5h.2"/></svg>';

const byId = (id) => document.getElementById(id);
const els = {
  card: byId("card"),
  shareBtn: byId("shareBtn"),
  playBtn: byId("playBtn"),
  playGlyph: byId("playGlyph"),
  voiceName: byId("voiceName"),
  subtitle: byId("subtitle"),
  localePill: byId("localePill"),
  localeFlag: byId("localeFlag"),
  localeName: byId("localeName"),
  localeSelect: byId("localeSelect"),
  transcript: byId("transcript"),
  editor: byId("editor"),
  modeSelect: byId("modeSelect"),
  generateBtn: byId("generateBtn"),
  note: byId("note"),
  attributes: byId("attributes"),
  toast: byId("toast"),
};

/** @type {Record<string, any> | null} */
let voice = null;
let voiceId = "";
/** "default" plays the stored preview; "custom" speaks the user's own text. */
let mode = "default";
let editing = false;
let busy = false;

/**
 * A playable clip and its word timing.
 * @typedef {{ src: string, transcript: string, stamps: {word:string,start:number,end:number}[] }} Clip
 */
/** @type {{ default: Clip | null, custom: Clip | null }} */
const clips = { default: null, custom: null };
/** @type {Clip | null} */
let loaded = null;
/** @type {{ el: HTMLElement, start: number }[]} */
let wordEls = [];
let activeIndex = -1;
let raf = 0;

const audio = new Audio();
audio.preload = "auto";

// ---------- helpers ----------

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

// ---------- playback ----------

function setPlayState({ playing = false, loading = false } = {}) {
  els.playGlyph.querySelector("path").setAttribute("d", playing ? PAUSE_PATH : PLAY_PATH);
  els.playBtn.classList.toggle("is-playing", playing);
  els.playBtn.classList.toggle("is-loading", loading);
  els.playBtn.setAttribute("aria-label", loading ? "Loading" : playing ? "Pause" : "Play preview");
}

function setBusy(next) {
  busy = next;
  els.generateBtn.disabled = next;
  els.generateBtn.querySelector(".spinner").hidden = !next;
  els.card.setAttribute("aria-busy", String(next));
  syncModeUi();
}

function clipDuration() {
  return Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 0;
}

/** Keep the spoken word in view inside the four-line transcript box. */
function followWord(el) {
  const box = els.transcript;
  if (box.scrollHeight <= box.clientHeight) return;
  const top = el.offsetTop - box.clientHeight / 3;
  if (Math.abs(box.scrollTop - top) > el.offsetHeight / 2) {
    box.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
  }
}

function highlight(time) {
  const next = wordEls.length ? activeWordIndex(wordEls, time) : -1;
  if (next === activeIndex) return;
  for (let i = 0; i < wordEls.length; i++) {
    wordEls[i].el.classList.toggle("active", i === next);
    wordEls[i].el.classList.toggle("spoken", i < next);
  }
  activeIndex = next;
  if (next >= 0) followWord(wordEls[next].el);
}

function tick() {
  highlight(audio.currentTime);
  raf = audio.paused ? 0 : requestAnimationFrame(tick);
}

function stopRaf() {
  if (raf) cancelAnimationFrame(raf);
  raf = 0;
}

function updateFade() {
  const box = els.transcript;
  const more = box.scrollHeight - box.scrollTop - box.clientHeight > 2;
  box.classList.toggle("fade", more);
}

// ---------- transcript ----------

function renderPlaceholder(text) {
  els.transcript.classList.add("placeholder");
  els.transcript.classList.remove("playing");
  els.transcript.textContent = text;
  wordEls = [];
  activeIndex = -1;
  updateFade();
}

function renderWords() {
  const clip = loaded;
  if (!clip?.transcript) {
    renderPlaceholder(clip ? "Transcript unavailable for this clip." : "Press play to hear this voice.");
    return;
  }
  const { tokens } = timedTokens(clip.transcript, clip.stamps, clipDuration(), clip.language);
  const frag = document.createDocumentFragment();
  const timed = [];
  for (const token of tokens) {
    if (!token.isWord) {
      frag.appendChild(document.createTextNode(token.text));
      continue;
    }
    const span = document.createElement("span");
    span.className = "word";
    span.textContent = token.text;
    span.dataset.index = String(timed.length);
    frag.appendChild(span);
    timed.push({ el: span, start: token.start });
  }
  setTextLanguage(els.transcript, clip.language);
  els.transcript.replaceChildren(frag);
  els.transcript.classList.remove("placeholder");
  els.transcript.scrollTop = 0;
  wordEls = timed;
  activeIndex = -2;
  highlight(audio.currentTime || 0);
  updateFade();
}

/** Estimated timing depends on the clip's length, so redo it once that is known. */
function retime() {
  if (!loaded || !wordEls.length) return;
  const { tokens, exact } = timedTokens(loaded.transcript, loaded.stamps, clipDuration(), loaded.language);
  if (exact) return;
  const starts = tokens.filter((t) => t.isWord).map((t) => t.start);
  wordEls = wordEls.map((w, i) => ({ el: w.el, start: starts[i] ?? Number.POSITIVE_INFINITY }));
  activeIndex = -2;
  highlight(audio.currentTime || 0);
}

/** `lang` picks fonts and line breaking; `dir="auto"` lays Hebrew and Arabic out right to left. */
function setTextLanguage(el, language) {
  if (language) el.lang = language;
  else el.removeAttribute("lang");
}

function loadClip(clip) {
  stopRaf();
  audio.pause();
  loaded = clip;
  audio.src = clip.src;
  editing = false;
  syncModeUi();
  renderWords();
}

async function playFrom(time) {
  if (typeof time === "number") audio.currentTime = time;
  try {
    await audio.play();
  } catch {
    setPlayState({ playing: false });
    setNote("Press play again to start audio.");
  }
}

// ---------- generating audio ----------

/** The same request the model would make, plus word timestamps and no saved file. */
const OUTPUT_FORMAT = { container: "wav", encoding: "pcm_s16le", sample_rate: 44100 };

function clipFrom(payload, transcript) {
  // Inline audio skips the ~3s upload; a download link still works if a server sends one.
  let src = null;
  if (typeof payload?.audio_base64 === "string" && payload.audio_base64) {
    src = `data:${payload.mime_type || "audio/wav"};base64,${payload.audio_base64}`;
  } else if (typeof payload?.download_url === "string" && payload.download_url.startsWith("https://")) {
    src = payload.download_url;
  }
  if (!src) throw new Error("The clip was generated but came back without audio.");
  return {
    src,
    transcript,
    stamps: Array.isArray(payload.words) ? payload.words : [],
    language: typeof payload.language === "string" ? payload.language : undefined,
  };
}

const SAMPLE_LINES = {
  en: (n) => `Hi, I'm ${n}. Here's a quick preview of how I sound.`,
  es: (n) => `Hola, soy ${n}. Así es como sueno.`,
  fr: (n) => `Bonjour, je suis ${n}. Voici un aperçu de ma voix.`,
  de: (n) => `Hallo, ich bin ${n}. So klinge ich.`,
  it: (n) => `Ciao, sono ${n}. Ecco come suono.`,
  pt: (n) => `Olá, eu sou ${n}. É assim que eu soo.`,
  nl: (n) => `Hoi, ik ben ${n}. Zo klink ik.`,
  // Non-Latin scripts leave the name out rather than mixing scripts mid-sentence.
  he: () => "שלום! ככה נשמע הקול שלי.",
  ar: () => "مرحبا! هكذا يبدو صوتي.",
  ja: () => "こんにちは。これが私の声です。",
  zh: () => "你好！这就是我的声音。",
  ko: () => "안녕하세요! 제 목소리는 이렇습니다.",
  hi: () => "नमस्ते! मेरी आवाज़ ऐसी है।",
  ta: () => "வணக்கம்! என் குரல் இப்படித்தான் இருக்கும்.",
  ru: () => "Привет! Вот как звучит мой голос.",
  uk: () => "Привіт! Ось так звучить мій голос.",
  th: () => "สวัสดี นี่คือเสียงของฉัน",
};

/** Two-letter language for `text_to_speech`, from the locale picked in the pill. */
function selectedLanguage() {
  return (els.localeSelect.value || voice?.language || "en").split(/[-_]/)[0].toLowerCase();
}

function sampleLine() {
  const name = (voice?.name || "").trim() || "this voice";
  return (SAMPLE_LINES[selectedLanguage()] ?? SAMPLE_LINES.en)(name);
}

/** One `text_to_speech` call; throws on failure. */
async function requestClip(transcript, language) {
  const payload = await callTool("text_to_speech", {
    transcript,
    voice_id: voiceId,
    language,
    output_format: OUTPUT_FORMAT,
    word_timestamps: true,
    // The card only needs to play the clip, so skip saving it: no upload, no file.
    save: false,
  });
  return { ...clipFrom(payload, transcript), language };
}

/**
 * The default line, requested as soon as the card knows the voice, so the first
 * Play starts at once instead of waiting about a second for generation.
 * @type {{ key: string, promise: Promise<Clip> } | null}
 */
let prefetch = null;

function prefetchDefault() {
  if (!voiceId) return null;
  const language = selectedLanguage();
  const text = sampleLine();
  const key = `${language}\n${text}`;
  if (prefetch?.key === key) return prefetch;
  const promise = requestClip(text, language);
  prefetch = { key, promise };
  promise.then(
    (clip) => {
      // Show the words as soon as they exist, unless the user moved on.
      if (prefetch?.key === key && mode === "default" && !loaded) {
        clips.default = clip;
        loadClip(clip);
      }
    },
    () => {
      // Play retries and reports the error; a failed prefetch stays quiet.
      if (prefetch?.key === key) prefetch = null;
    },
  );
  return prefetch;
}

/** Before the clip arrives, show the line it will speak. */
function showPendingLine() {
  if (mode !== "default" || loaded || !voice) return;
  els.transcript.classList.remove("placeholder", "playing");
  setTextLanguage(els.transcript, selectedLanguage());
  els.transcript.textContent = sampleLine();
  wordEls = [];
  activeIndex = -1;
  updateFade();
}

async function generate(text) {
  const transcript = String(text ?? "").trim();
  if (!transcript) {
    setNote("Type something for the voice to say.", true);
    els.editor.focus();
    return null;
  }
  setNote("");
  setBusy(true);
  setPlayState({ loading: true });
  try {
    return await requestClip(transcript, selectedLanguage());
  } catch (err) {
    setNote(err?.message || "Generation failed.", true);
    return null;
  } finally {
    setBusy(false);
    setPlayState({ playing: !audio.paused });
  }
}

/** The line the card is showing, so a shared link opens the Playground on the same text. */
function currentLine() {
  if (mode === "custom") return (els.editor.hidden ? clips.custom?.transcript : els.editor.value) || "";
  return loaded?.transcript || sampleLine();
}

/**
 * Play starts only after a few seconds of generation, past the click that asked
 * for it, and some browsers (Safari) then block it. Playing a silent clip during
 * the click unlocks this audio element for the later play.
 */
let audioUnlocked = false;
function unlockAudio() {
  if (audioUnlocked || audio.getAttribute("src")) return;
  audioUnlocked = true;
  const silent = "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQQAAAAAAAAA";
  audio.src = silent;
  audio.play().then(
    () => {
      audio.pause();
      if (audio.getAttribute("src") === silent) audio.removeAttribute("src");
    },
    () => {
      if (audio.getAttribute("src") === silent) audio.removeAttribute("src");
    },
  );
}

// ---------- actions ----------

/** Custom text the user wants to hear: the editor while it's open, else the last clip's. */
function customText() {
  return (els.editor.hidden ? clips.custom?.transcript : els.editor.value)?.trim() ?? "";
}

/** True when the custom clip no longer matches the text or language on screen. */
function customClipStale() {
  const clip = clips.custom;
  return !clip || clip.transcript !== customText() || clip.language !== selectedLanguage();
}

async function onPlay() {
  if (busy || !voiceId) return;
  unlockAudio();
  // Edited text (or a new language) needs a new clip, not a replay of the old one.
  if (mode === "custom" && (!els.editor.hidden || customClipStale())) {
    if (customClipStale()) {
      await onGenerate();
      return;
    }
    // Same text and language as the clip: close the editor and play it from the start.
    loadClip(clips.custom);
  }
  if (loaded && audio.getAttribute("src") === loaded.src) {
    if (audio.paused) await playFrom(audio.ended ? 0 : undefined);
    else audio.pause();
    return;
  }
  if (mode === "custom") {
    await onGenerate();
    return;
  }
  let clip = clips.default;
  if (!clip) {
    // Usually already prefetched; otherwise this starts (or retries) the request.
    const pending = prefetchDefault();
    setNote("");
    setBusy(true);
    setPlayState({ loading: true });
    try {
      clip = await pending.promise;
    } catch (err) {
      setNote(err?.message || "Generation failed.", true);
      return;
    } finally {
      setBusy(false);
      setPlayState({ playing: !audio.paused });
    }
  }
  if (mode !== "default") return;
  clips.default = clip;
  loadClip(clip);
  await playFrom(0);
}

async function onGenerate() {
  if (busy) return;
  unlockAudio();
  const clip = await generate(els.editor.hidden ? customText() : els.editor.value);
  if (!clip) return;
  clips.custom = clip;
  loadClip(clip);
  await playFrom(0);
}

function syncModeUi() {
  const custom = mode === "custom";
  const showEditor = custom && (editing || !clips.custom);
  els.editor.hidden = !showEditor;
  els.transcript.hidden = showEditor;
  els.generateBtn.hidden = !custom;
  els.generateBtn.querySelector(".label").textContent = busy
    ? "Generating…"
    : showEditor
      ? "Generate"
      : "Edit";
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
    return;
  }
  loaded = null;
  audio.removeAttribute("src");
  audio.load();
  editing = mode === "custom";
  renderWords();
  syncModeUi();
  if (mode === "custom") {
    if (!els.editor.value) els.editor.value = clips.default?.transcript || sampleLine();
    els.editor.focus();
    els.editor.select();
  }
}

// ---------- voice ----------

function option(value, label, selected = false) {
  const opt = document.createElement("option");
  opt.value = value;
  opt.textContent = label;
  opt.selected = selected;
  return opt;
}

function showLocale() {
  const tag = els.localeSelect.value;
  els.localeFlag.textContent = localeFlag(tag);
  els.localeName.textContent = localeLabel(tag);
}

function span(text, cls) {
  const el = document.createElement("span");
  if (cls) el.className = cls;
  el.textContent = text;
  return el;
}

function renderAttributes(v) {
  const rows = [];
  const add = (label, node) => rows.push([label, node]);

  if (voiceId) {
    const row = document.createElement("div");
    row.className = "id-row";
    const id = document.createElement("span");
    id.className = "mono";
    id.title = voiceId;
    const tail = voiceId.length > 16 ? voiceId.slice(-8) : "";
    id.append(span(tail ? voiceId.slice(0, -8) : voiceId, "id-head"), span(tail, "id-tail"));
    const copy = document.createElement("button");
    copy.type = "button";
    copy.className = "icon-btn";
    copy.setAttribute("aria-label", "Copy voice ID");
    copy.title = "Copy voice ID";
    copy.innerHTML = COPY_ICON;
    copy.addEventListener("click", async () => {
      toast((await copyText(voiceId)) ? "Voice ID copied" : "Couldn't copy the voice ID");
    });
    row.append(id, copy);
    add("Voice ID", row);
  }
  if (typeof v.description === "string" && v.description.trim()) {
    add("Description", span(v.description.trim()));
  }
  const locales = voiceLocales(v);
  if (locales.length) {
    const list = () => {
      const wrap = document.createElement("div");
      wrap.className = "lang-list";
      wrap.append(...locales.map((l) => span(`${localeFlag(l)} ${localeLabel(l)}`.trim())));
      return wrap;
    };
    if (locales.length > 1) {
      const toggle = document.createElement("button");
      toggle.type = "button";
      toggle.className = "languages-toggle";
      toggle.textContent = `${locales.length} languages`;
      toggle.addEventListener("click", () => toggle.replaceWith(list()));
      add("Languages", toggle);
    } else {
      add("Languages", list());
    }
  }
  const age = v.age ?? v.age_group;
  if (age != null && String(age).trim()) add("Age", span(titleCase(age)));
  const useCases = (Array.isArray(v.use_cases) ? v.use_cases : []).filter((u) => typeof u === "string");
  if (useCases.length) {
    const wrap = document.createElement("div");
    wrap.className = "pills";
    wrap.append(...useCases.map((u) => span(titleCase(u), "pill")));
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
  els.attributes.replaceChildren(frag);
  els.attributes.hidden = rows.length === 0;
}

function setVoiceId(id) {
  voiceId = id;
  els.shareBtn.hidden = !id;
  els.playBtn.disabled = !id;
}

function renderVoice(v) {
  voice = v;
  if (typeof v.id === "string") setVoiceId(v.id);
  els.voiceName.textContent = (v.name || "Voice").trim();
  els.voiceName.classList.remove("skeleton");

  const sub = [];
  if (typeof v.tagline === "string" && v.tagline.trim()) sub.push(v.tagline.trim());
  if (v.gender && GENDERS[v.gender]) sub.push(GENDERS[v.gender]);
  els.subtitle.textContent = sub.join(" · ");
  els.subtitle.hidden = !sub.length;

  const locales = voiceLocales(v);
  els.localeSelect.replaceChildren(
    ...locales.map((l, i) => option(l, `${localeFlag(l)} ${localeLabel(l)}`.trim(), i === 0)),
  );
  els.localePill.hidden = locales.length === 0;
  els.localePill.classList.toggle("single", locales.length < 2);
  els.localeSelect.disabled = locales.length < 2;
  showLocale();

  renderAttributes(v);
  els.card.setAttribute("aria-busy", "false");
  showPendingLine();
  prefetchDefault();
}

// ---------- events ----------

els.playBtn.addEventListener("click", onPlay);
els.generateBtn.addEventListener("click", () => {
  if (!els.editor.hidden) {
    onGenerate();
    return;
  }
  audio.pause();
  setNote("");
  editing = true;
  if (clips.custom) els.editor.value = clips.custom.transcript;
  syncModeUi();
  els.editor.focus();
});
els.editor.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
    e.preventDefault();
    onGenerate();
  }
});
els.modeSelect.addEventListener("change", () => setMode(els.modeSelect.value));
els.localeSelect.addEventListener("change", () => {
  showLocale();
  // The sample line follows the language: drop the old clip and fetch the new one.
  clips.default = null;
  if (mode === "default") {
    loaded = null;
    audio.pause();
    audio.removeAttribute("src");
    showPendingLine();
  }
  prefetchDefault();
});

els.transcript.addEventListener("scroll", updateFade);
els.transcript.addEventListener("click", (e) => {
  const target = e.target instanceof Element ? e.target.closest(".word") : null;
  // While audio plays, a word click seeks to it; otherwise the click edits the line.
  if (target && loaded && !audio.paused) {
    const word = wordEls[Number(target.dataset.index)];
    if (word && Number.isFinite(word.start)) {
      audio.currentTime = word.start;
      activeIndex = -2;
      highlight(word.start + 0.001);
    }
    return;
  }
  editLine();
});

/** Open the editor on the line the card shows, so the user can change it and Generate. */
function editLine() {
  if (els.transcript.classList.contains("placeholder") && !voice) return;
  const line = currentLine();
  audio.pause();
  stopRaf();
  setNote("");
  if (mode !== "custom") {
    // The default clip's audio must not play under the new text.
    mode = "custom";
    setNote("");
    loaded = null;
    audio.removeAttribute("src");
  }
  editing = true;
  els.editor.value = line;
  setTextLanguage(els.editor, selectedLanguage());
  syncModeUi();
  els.editor.focus();
  els.editor.setSelectionRange(line.length, line.length);
}

els.shareBtn.addEventListener("click", async () => {
  if (!voiceId) return;
  const url = shareUrl(voiceId, currentLine());
  toast((await copyText(url)) ? "Link copied" : "Couldn't copy the link");
});

audio.addEventListener("play", () => {
  setPlayState({ playing: true });
  els.transcript.classList.add("audio-on");
  els.transcript.classList.add("playing");
  stopRaf();
  raf = requestAnimationFrame(tick);
});
audio.addEventListener("pause", () => {
  setPlayState({ playing: false });
  els.transcript.classList.remove("audio-on");
  stopRaf();
});
audio.addEventListener("ended", () => {
  setPlayState({ playing: false });
  stopRaf();
  els.transcript.classList.remove("playing");
  for (const w of wordEls) w.el.classList.remove("active", "spoken");
  activeIndex = -1;
});
audio.addEventListener("loadedmetadata", () => retime());
audio.addEventListener("error", () => {
  // No clip, or the silent unlock clip (a sandbox may block data: audio): nothing to report.
  if (!loaded || audio.getAttribute("src") !== loaded.src) return;
  setPlayState({ playing: false });
  setNote("Couldn't play this clip.", true);
});
new ResizeObserver(updateFade).observe(els.transcript);

// ---------- host ----------

const app = new App({ name: "Cartesia Voice Preview", version: "1.0.0" });
app.ontoolinput = (params) => {
  const id = params?.arguments?.voice_id;
  if (typeof id === "string" && id && !voiceId) setVoiceId(id);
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
// A change carries only what changed (e.g. displayMode alone); the merged
// context keeps the host's theme. With no host theme, follow the OS.
app.addEventListener("hostcontextchanged", (ctx) => {
  applyThemeFromHostContext(app.getHostContext() ?? ctx);
});
applyThemeFromHostContext(null);
await app.connect();
applyThemeFromHostContext(app.getHostContext());
