import { els } from "./dom.js";

let systemSettings = "your computer's microphone settings";
if (/mac/i.test(navigator.userAgent)) {
  systemSettings = "System Settings › Privacy & Security › Microphone";
}

/** What the microphone card shows. The call card replaces it once access is granted. */
const STATES = {
  ask: { button: "Enable microphone" },
  waiting: { button: "Waiting…" },
  granted: {},
  blocked: { help: "Microphone access is unavailable in this chat." },
  denied: {
    title: "Microphone blocked",
    help: "Open microphone permissions in your app or browser settings and allow access. Then ask to call again.",
  },
  missing: { help: "Connect a microphone and try again.", button: "Check microphone" },
  system: { help: `Allow your browser in ${systemSettings}.`, button: "Check microphone" },
  busy: { help: "Close the app that's using it, then try again.", button: "Check microphone" },
  unavailable: { help: "Try again in a moment.", button: "Check microphone" },
};

let state = "ask";
let permission;

function show(next) {
  state = next;
  const { title = "Microphone access", help = "", button = "" } = STATES[state];
  els.micCard.hidden = state === "granted";
  els.callCard.hidden = state !== "granted";
  els.micTitle.textContent = title;
  els.micHelp.textContent = help;
  els.micHelp.hidden = !help;
  els.micBtn.textContent = button;
  els.micBtn.hidden = !button;
  els.micBtn.disabled = state === "waiting";
}

function hostBlocksMic() {
  const policy = document.permissionsPolicy ?? document.featurePolicy;
  return !navigator.mediaDevices?.getUserMedia || policy?.allowsFeature("microphone") === false;
}

/** Says whether access is already known to be off, showing the microphone card if so. */
export function micIsBlocked() {
  if (hostBlocksMic()) show("blocked");
  else if (permission?.state === "denied") show("denied");
  else return false;
  return true;
}

/** Explains why `getUserMedia` failed. */
export function showMicError({ name, message }) {
  if (hostBlocksMic()) show("blocked");
  else if (name === "NotAllowedError" && /system/i.test(message)) show("system");
  else if (name === "NotAllowedError") show("denied");
  else if (name === "NotFoundError" || name === "OverconstrainedError") show("missing");
  else if (name === "NotReadableError" || name === "AbortError") show("busy");
  else show("unavailable");
}

async function requestMic() {
  if (micIsBlocked()) return;
  show("waiting");
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    for (const track of stream.getTracks()) track.stop();
    show("granted");
    els.previewBtn.focus({ preventScroll: true });
  } catch (error) {
    showMicError(error);
  }
}

/** Keeps the card in step with the browser's microphone setting, except during a call. */
export async function watchMicPermission(inCall) {
  micIsBlocked();
  // Not every browser lets a page ask about the microphone.
  permission = await navigator.permissions?.query({ name: "microphone" }).catch(() => undefined);
  const update = () => {
    if (inCall() || micIsBlocked()) return;
    if (state === "denied") show("ask");
  };
  update();
  permission?.addEventListener("change", update);
}

els.micBtn.addEventListener("click", requestMic);
