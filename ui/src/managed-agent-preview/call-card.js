import { startAgentCall } from "./agent-call.js";
import { els, formatTime } from "./dom.js";
import { micIsBlocked, showMicError } from "./microphone.js";
import { readLevel } from "./orb.js";
import { createTranscriptView, followTranscript } from "./transcript-view.js";
import { applyTurnEvent, finishTurns } from "./transcript.js";

const TICK_MS = 50;
/** Keeps "Speaking" through the natural gaps in speech. */
const SPEAKING_HOLD_MS = 400;

let call;
let muted = false;

export const inCall = () => Boolean(call);
export const endCall = () => call?.end();
/** The audio the agent is playing, or undefined between calls. */
export const callOutput = () => call?.output;

function setMuted(next) {
  muted = next;
  call.setMuted(muted);
  let label = "Mute";
  if (muted) label = "Unmute";
  els.muteBtn.setAttribute("aria-label", label);
  els.muteBtn.setAttribute("aria-pressed", String(muted));
  els.muteCaption.textContent = label;
}

function render(status, startedAt) {
  const isIdle = status === "Idle";
  els.idleDetail.hidden = !isIdle;
  els.callDetail.hidden = isIdle;
  els.transcript.hidden = isIdle;
  els.previewBtn.hidden = !isIdle;
  els.controls.hidden = isIdle;
  els.liveControls.hidden = !inCall();
  els.againBtn.hidden = inCall();
  // Setting the same status again would make screen readers repeat it.
  if (els.status.textContent !== status) els.status.textContent = status;
  els.elapsed.textContent = formatTime((Date.now() - startedAt) / 1000);
}

function appendText(parent, className, text) {
  const node = document.createElement("p");
  node.className = className;
  node.textContent = text;
  parent.append(node);
}

/** Runs one call, adding its transcript below those of earlier calls. */
export function startCall(agentName, createSession) {
  if (inCall() || micIsBlocked()) return;
  const startedAt = Date.now();
  const hadCall = els.turns.children.length > 0;
  const lastElapsed = els.elapsed.textContent;
  let connection = "Connecting";
  let isReady = false;
  let turns = [];
  let agentLevel = 0;
  let audibleUntil = 0;
  const transcript = createTranscriptView(agentName, {
    user: () => call?.getMicLevel() ?? 0,
    assistant: () => agentLevel,
  });

  function readStatus() {
    if (!isReady) return connection;
    const speaking = turns.filter((turn) => !turn.ended).map((turn) => turn.role);
    // Both speak at once during an interruption; the caller is the one being heard.
    if (speaking.includes("user")) return "Listening";
    if (speaking.includes("assistant") || performance.now() < audibleUntil) return "Speaking";
    return "Listening";
  }

  function tick() {
    agentLevel += (readLevel(call.output) - agentLevel) * 0.3;
    if (agentLevel > 0.01) audibleUntil = performance.now() + SPEAKING_HOLD_MS;
    render(readStatus(), startedAt);
  }

  function close() {
    clearInterval(ticker);
    call = undefined;
  }

  call = startAgentCall({
    createSession,
    onOpen() {
      connection = "Connected";
    },
    onReady() {
      isReady = true;
    },
    onTurnEvent(event) {
      turns = applyTurnEvent(turns, event);
      transcript.render(turns);
    },
    onMicError(error) {
      close();
      transcript.root.remove();
      if (hadCall) {
        render("Call ended", startedAt);
        els.elapsed.textContent = lastElapsed;
      } else {
        render("Idle", startedAt);
      }
      showMicError(error);
    },
    onEnd(error) {
      close();
      turns = finishTurns(turns);
      transcript.render(turns);
      render("Call ended", startedAt);
      if (turns.length === 0) {
        appendText(transcript.root, "empty", "This call ended before anyone spoke.");
      }
      if (isReady) {
        appendText(transcript.root, "divider detail", `Call ended · ${els.elapsed.textContent}`);
      }
      els.problem.hidden = !error;
      if (!error) return;
      let problem = "Couldn’t connect to the agent.";
      if (isReady) problem = "The call was cut off.";
      els.problem.textContent = `${problem} ${error.message}`.trim();
    },
  });
  const ticker = setInterval(tick, TICK_MS);
  setMuted(false);
  els.problem.hidden = true;
  els.turns.append(transcript.root);
  followTranscript();
  render(connection, startedAt);
}

els.muteBtn.addEventListener("click", () => setMuted(!muted));
els.endBtn.addEventListener("click", endCall);
