import { els } from "./dom.js";

let systemSettings = "your computer's microphone settings";
if (/mac/i.test(navigator.userAgent)) {
  systemSettings = "System Settings › Privacy & Security › Microphone";
}

/** What the microphone card shows. It replaces the call card, except when "ready". */
const STATES = {
  ready: {},
  waiting: { help: "Allow microphone access to start talking.", button: "Waiting…" },
  blocked: { help: "Microphone access is unavailable in this chat." },
  denied: {
    help: "Microphone blocked. Open microphone permissions in your app or browser settings and allow access. Then ask to call again.",
  },
  dismissed: {
    help: "Microphone access wasn't allowed. Try again, or check your app or browser settings.",
    button: "Try again",
  },
  missing: { help: "Connect a microphone and try again.", button: "Check microphone" },
  system: { help: `Allow your browser in ${systemSettings}.`, button: "Check microphone" },
  busy: { help: "Close the app that's using it, then try again.", button: "Check microphone" },
  unavailable: { help: "Try again in a moment.", button: "Check microphone" },
};

let state = "ready";
let permission;

function show(next) {
  state = next;
  const { help = "", button = "" } = STATES[state];
  els.micCard.hidden = state === "ready";
  els.callCard.hidden = state !== "ready";
  els.micHelp.textContent = help;
  els.micBtn.textContent = button;
  els.micBtn.hidden = !button;
  els.micBtn.disabled = state === "waiting";
}

function hostBlocksMic() {
  const policy = document.permissionsPolicy ?? document.featurePolicy;
  return !navigator.mediaDevices?.getUserMedia || policy?.allowsFeature("microphone") === false;
}

/**
 * Says whether the host never offers the microphone, showing the microphone card if so.
 * A "denied" permission doesn't count: Claude desktop reports it before anyone has asked.
 */
export function micIsBlocked() {
  if (!hostBlocksMic()) return false;
  show("blocked");
  return true;
}

/** Explains why `getUserMedia` failed. */
export function showMicError({ name, message }) {
  if (hostBlocksMic()) show("blocked");
  else if (name === "NotAllowedError" && /system/i.test(message)) show("system");
  else if (name === "NotAllowedError" && permission?.state === "denied") show("denied");
  else if (name === "NotAllowedError") show("dismissed");
  else if (name === "NotFoundError" || name === "OverconstrainedError") show("missing");
  else if (name === "NotReadableError" || name === "AbortError") show("busy");
  else show("unavailable");
}

export const micIsAllowed = () => permission?.state === "granted";

/** Asks for the microphone, and says whether it can be used. */
export async function requestMic() {
  if (micIsBlocked()) return false;
  show("waiting");
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    for (const track of stream.getTracks()) track.stop();
    show("ready");
    return true;
  } catch (error) {
    showMicError(error);
    return false;
  }
}

/** Keeps the card in step with the browser's microphone setting, except during a call. */
export async function watchMicPermission(inCall) {
  micIsBlocked();
  // Not every browser lets a page ask about the microphone.
  permission = await navigator.permissions?.query({ name: "microphone" }).catch(() => undefined);
  const update = () => {
    if (inCall() || micIsBlocked() || permission?.state === "denied") return;
    if (state === "denied" || state === "dismissed") show("ready");
  };
  update();
  permission?.addEventListener("change", update);
}

els.micBtn.addEventListener("click", async () => {
  if (!(await requestMic())) return;
  // Only the one on screen takes focus.
  for (const button of [els.previewBtn, els.againBtn]) button.focus({ preventScroll: true });
});
