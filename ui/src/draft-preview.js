import { App, applyHostStyleVariables } from "@modelcontextprotocol/ext-apps/app-with-deps";

import { startAgentCall } from "./agent-call.js";
import { drawOrb } from "./orb.js";
import { createSpeechMeter, readLevel } from "./speech-meter.js";
import { applyTurnEvent, finishTurns, responseLatency } from "./transcript.js";
import { createTurnView, element, formatTime } from "./turn-view.js";

const TICK_MS = 50;
/** Keeps "Speaking" through the natural gaps in speech. */
const SPEAKING_HOLD_MS = 400;
const FOLLOW_THRESHOLD_PX = 24;
const SILENCE = { level: 0, onset: 0, pitch: 0, brightness: 0.5 };

let systemSettings = "your computer's microphone settings";
if (/mac/i.test(navigator.userAgent)) {
  systemSettings = "System Settings › Privacy & Security › Microphone";
}
/** What to do about each microphone problem. */
const MIC_HELP = {
  blocked: "Microphone access is unavailable in this chat.",
  denied:
    "Open microphone permissions in your app or browser settings and allow access. Then ask to call again.",
  missing: "Connect a microphone and try again.",
  system: `Allow your browser in ${systemSettings}.`,
  busy: "Close the app that's using it, then try again.",
  unavailable: "Try again in a moment.",
};

const els = Object.fromEntries(
  [...document.querySelectorAll("[id]")].map((node) => [node.id, node]),
);
const app = new App({ name: "Cartesia Draft Preview", version: "1.0.0" });
const readSpeech = createSpeechMeter();
/** The latest `preview_agent_draft` result. */
let preview;
/** ask, waiting, granted, or a key of `MIC_HELP`. */
let mic = "ask";
let micPermission;
let call;
let connected = false;
let muted = false;
let startedAt = 0;
let connection = "";
let ticker = 0;
let agentLevel = 0;
let audibleUntil = 0;
let turns = [];
/** Turn views of the current call, by turn ID. */
let views = new Map();
let following = true;
let lastScrollTop = 0;

// Microphone access

function hostBlocksMic() {
  const policy = document.permissionsPolicy ?? document.featurePolicy;
  return !navigator.mediaDevices?.getUserMedia || policy?.allowsFeature("microphone") === false;
}

function micProblem({ name, message }) {
  if (hostBlocksMic()) return "blocked";
  if (name === "NotAllowedError" && /system/i.test(message)) return "system";
  if (name === "NotAllowedError") return "denied";
  if (name === "NotFoundError" || name === "OverconstrainedError") return "missing";
  if (name === "NotReadableError" || name === "AbortError") return "busy";
  return "unavailable";
}

function setMic(next) {
  mic = next;
  const help = MIC_HELP[mic];
  els.micCard.hidden = mic === "granted";
  els.callCard.hidden = mic !== "granted";
  els.micTitle.textContent = "Microphone access";
  if (mic === "denied") els.micTitle.textContent = "Microphone blocked";
  els.micHelp.textContent = help;
  els.micHelp.hidden = !help;
  els.micBtn.hidden = mic === "blocked" || mic === "denied";
  els.micBtn.parentElement.classList.toggle("with-action", !els.micBtn.hidden);
  els.micBtn.disabled = mic === "waiting";
  els.micBtn.setAttribute("aria-busy", String(mic === "waiting"));
  els.micBtn.textContent = "Enable microphone";
  if (help) els.micBtn.textContent = "Check microphone";
  if (mic === "waiting") els.micBtn.textContent = "Waiting…";
}

/** Shows the microphone card if access is already known to be off. */
function micIsBlocked() {
  if (hostBlocksMic()) setMic("blocked");
  else if (micPermission?.state === "denied") setMic("denied");
  else return false;
  return true;
}

async function requestMic() {
  if (micIsBlocked()) return;
  setMic("waiting");
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    for (const track of stream.getTracks()) track.stop();
    setMic("granted");
    els.previewBtn.focus({ preventScroll: true });
  } catch (error) {
    setMic(micProblem(error));
  }
}

async function watchMicPermission() {
  micIsBlocked();
  // Not every browser lets a page ask about the microphone.
  micPermission = await navigator.permissions?.query({ name: "microphone" }).catch(() => undefined);
  const update = () => {
    if (call || micIsBlocked()) return;
    if (mic === "denied") setMic("ask");
  };
  if (!micPermission) return;
  update();
  micPermission.addEventListener("change", update);
}

// Call

function setMuted(next) {
  muted = next;
  call?.setMuted(muted);
  let label = "Mute";
  if (muted) label = "Unmute";
  els.muteBtn.setAttribute("aria-label", label);
  els.muteBtn.setAttribute("aria-pressed", String(muted));
  els.muteCaption.textContent = label;
}

function callStatus() {
  if (!call) return "Call ended";
  if (!connected) return connection;
  const speaking = turns.filter((turn) => !turn.ended).map((turn) => turn.role);
  // Both speak at once during an interruption; the caller is the one being heard.
  if (speaking.includes("user")) return "Listening";
  if (speaking.includes("assistant") || performance.now() < audibleUntil) return "Speaking";
  return "Listening";
}

function setText(node, text) {
  // Setting the same text again would make screen readers repeat it.
  if (node.textContent !== text) node.textContent = text;
}

function renderCall() {
  const live = Boolean(call);
  els.callCard.setAttribute("aria-label", "Live call");
  els.callHeader.classList.toggle("with-action", !live);
  els.previewBtn.hidden = live;
  els.idleDetail.hidden = true;
  els.callDetail.hidden = false;
  els.transcript.hidden = false;
  els.controls.hidden = !live;
  setText(els.status, callStatus());
  setText(els.elapsed, formatTime((Date.now() - startedAt) / 1000));
}

function tick() {
  agentLevel += (readLevel(call.output) - agentLevel) * 0.3;
  if (agentLevel > 0.01) audibleUntil = performance.now() + SPEAKING_HOLD_MS;
  renderCall();
}

/** Leaves the last call above the new one, under a divider. */
function keepLastCall() {
  els.turns.querySelector(".empty")?.remove();
  if (els.elapsed.dataset.keep) {
    const label = `Call ended · ${els.elapsed.textContent}`;
    els.turns.append(element("div", "divider detail", label));
  }
}

function start() {
  if (call || micIsBlocked()) return;
  hideTip();
  els.problem.hidden = true;
  keepLastCall();
  turns = [];
  views = new Map();
  following = true;
  connected = false;
  connection = "Connecting";
  agentLevel = 0;
  audibleUntil = 0;
  startedAt = Date.now();
  call = startAgentCall({ createSession, onOpen, onReady, onTurnEvent, onMicError, onEnd });
  setMuted(false);
  ticker = setInterval(tick, TICK_MS);
  renderCall();
}

async function createSession() {
  const result = await app.callServerTool(
    {
      name: "start_agent_draft_preview",
      arguments: {
        agent_id: preview.agentId,
        config_overrides: preview.configOverrides,
        dynamic_variables: preview.dynamicVariables,
      },
    },
    { timeout: 15_000 },
  );
  if (result.isError) throw new Error(result.content?.[0]?.text);
  return result._meta.session.url;
}

function onOpen() {
  connection = "Connected";
}

function onReady() {
  connected = true;
}

function onTurnEvent(event) {
  turns = applyTurnEvent(turns, event);
  renderTurns();
}

function onMicError(error) {
  clearInterval(ticker);
  call = undefined;
  els.turns.replaceChildren();
  delete els.elapsed.dataset.keep;
  els.callCard.setAttribute("aria-label", "Preview");
  els.callHeader.classList.add("with-action");
  els.previewBtn.hidden = false;
  els.idleDetail.hidden = false;
  els.callDetail.hidden = true;
  els.transcript.hidden = true;
  els.controls.hidden = true;
  setMic(micProblem(error));
}

function onEnd(error) {
  clearInterval(ticker);
  call = undefined;
  turns = finishTurns(turns);
  renderTurns();
  if (turns.length === 0) {
    els.turns.append(element("p", "empty", "This call ended before anyone spoke."));
  }
  delete els.elapsed.dataset.keep;
  // A call that never connected leaves nothing to compare the next one with.
  if (connected || turns.length > 0) els.elapsed.dataset.keep = "true";
  renderCall();
  els.problem.textContent = "Couldn’t connect to the draft.";
  els.problem.hidden = !error;
}

// Transcript

function follow() {
  if (following) {
    els.viewport.scrollTop = els.viewport.scrollHeight;
    lastScrollTop = els.viewport.scrollTop;
  }
  els.latestBtn.inert = following;
}

function renderTurns() {
  const next = new Map();
  turns.forEach((turn, i) => {
    const latency = responseLatency(turn, turns[i - 1]);
    let shown = views.get(turn.id);
    if (!shown) {
      let level = () => call?.getMicLevel() ?? 0;
      if (turn.role === "assistant") level = () => agentLevel;
      shown = { view: createTurnView(preview.agentName, level) };
    }
    if (shown.turn !== turn || shown.latency !== latency) shown.view.update(turn, latency);
    next.set(turn.id, { view: shown.view, turn, latency });
  });
  for (const [id, { view }] of views) if (!next.has(id)) view.root.remove();
  views = next;
  // Moving only what is out of place keeps focus and animations.
  let after = null;
  for (const { view } of [...views.values()].reverse()) {
    if (!view.root.isConnected || view.root.nextSibling !== after) {
      els.turns.insertBefore(view.root, after);
    }
    after = view.root;
  }
}

// Card

function hideTip() {
  els.previewTip.classList.remove("open");
}

function showTip() {
  const button = els.previewBtn.getBoundingClientRect();
  const width = els.previewTip.offsetWidth;
  const center = button.left + button.width / 2;
  const left = Math.max(5, Math.min(center - width / 2, innerWidth - width - 5));
  els.previewTip.style.left = `${left}px`;
  els.previewTip.style.top = `${button.bottom + 4}px`;
  els.previewTip.style.setProperty("--arrow", `${center - left}px`);
  els.previewTip.classList.add("open");
}

function showPreview(result) {
  if (result.isError || !result.structuredContent) {
    showUnavailable();
    return;
  }
  const first = !preview;
  preview = { ...result.structuredContent, ...result._meta };
  els.loading.hidden = true;
  els.preview.hidden = false;
  els.micAgent.textContent = preview.agentName;
  els.name.textContent = preview.agentName;
  els.name.title = preview.agentName;
  els.link.value = preview.playgroundUrl;
  if (!first) return;
  els.orb.setAttribute("aria-label", `${preview.agentName} voice orb`);
  drawOrb(els.orb, preview.agentId, () => {
    if (!call) return SILENCE;
    return readSpeech(call.output);
  });
}

function showUnavailable() {
  els.preview.hidden = true;
  els.loading.hidden = false;
  els.loading.setAttribute("role", "alert");
  els.loading.textContent = "Couldn't load the draft preview.";
}

function applyTheme() {
  // Change notifications can omit fields, so read the merged context.
  const context = app.getHostContext();
  document.documentElement.classList.toggle("dark", context?.theme === "dark");
  if (context?.styles?.variables) applyHostStyleVariables(context.styles.variables);
}

async function openPlayground() {
  els.openBtn.disabled = true;
  els.openFailed.hidden = true;
  const opened = await app.openLink({ url: preview.playgroundUrl }).catch(() => undefined);
  els.openFailed.hidden = Boolean(opened) && !opened.isError;
  els.openBtn.disabled = false;
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(preview.playgroundUrl);
  } catch {
    els.link.hidden = false;
    els.link.focus({ preventScroll: true });
    els.link.select();
    return;
  }
  els.link.hidden = true;
  els.copyBtn.textContent = "Copied";
  els.copied.textContent = "Playground link copied.";
  setTimeout(() => {
    els.copyBtn.textContent = "Copy link";
    els.copied.textContent = "";
  }, 2000);
}

els.micBtn.addEventListener("click", requestMic);
els.previewBtn.addEventListener("click", start);
els.previewBtn.addEventListener("pointerenter", showTip);
els.previewBtn.addEventListener("pointerleave", hideTip);
els.previewBtn.addEventListener("focus", () => {
  if (els.previewBtn.matches(":focus-visible")) showTip();
});
els.previewBtn.addEventListener("blur", hideTip);
els.muteBtn.addEventListener("click", () => setMuted(!muted));
els.endBtn.addEventListener("click", () => call.end());
els.latestBtn.addEventListener("click", () => {
  els.viewport.scrollTo({ top: els.viewport.scrollHeight, behavior: "smooth" });
});
els.viewport.addEventListener("scroll", () => {
  const { scrollHeight, scrollTop, clientHeight } = els.viewport;
  const atEnd = scrollHeight - scrollTop - clientHeight < FOLLOW_THRESHOLD_PX;
  // New text can arrive before an auto-scroll's event, so only scrolling up stops following.
  if (atEnd) following = true;
  else if (scrollTop < lastScrollTop) following = false;
  lastScrollTop = scrollTop;
  els.latestBtn.inert = following;
});
// Also follows content that grows in place, such as an opened tool call.
new ResizeObserver(follow).observe(els.turns);
els.openBtn.addEventListener("click", openPlayground);
els.copyBtn.addEventListener("click", copyLink);
window.addEventListener("pagehide", () => call?.end());

app.addEventListener("toolresult", showPreview);
app.addEventListener("hostcontextchanged", applyTheme);
app.onteardown = async () => {
  call?.end();
  return {};
};
void watchMicPermission();
await app.connect().catch(showUnavailable);
applyTheme();
