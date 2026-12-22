import { els, formatTime } from "./dom.js";
import { responseLatency } from "./transcript.js";
import { animateVoiceBars } from "./voice-bars.js";

const TOOL_TYPES = { system: "System tool", webhook: "Webhook tool", client: "Client tool" };

function clone(template) {
  const root = template.content.firstElementChild.cloneNode(true);
  return { root, find: (selector) => root.querySelector(selector) };
}

function formatArguments(args) {
  const lines = Object.entries(args).map(([name, value]) => {
    if (typeof value === "string") return `${name}: ${value}`;
    return `${name}: ${JSON.stringify(value)}`;
  });
  return lines.join("\n") || "Nothing";
}

function createToolView({ name, type, arguments: args, result, is_error: failed }) {
  const { root, find } = clone(els.toolTemplate);
  find(".tool-name").textContent = name;
  find(".type").textContent = TOOL_TYPES[type];
  find(".sent").textContent = formatArguments(args);
  find(".result").textContent = result;
  if (failed) {
    root.classList.add("failed");
    find(".tool-failed").textContent = ", failed";
    find(".result-label").textContent = "Failed with";
    find(".result").textContent = result || "No details";
  }
  return root;
}

function turnState({ ended, text }) {
  if (!ended && !text) return "waiting";
  if (!ended) return "speaking";
  // A turn that only called a tool says nothing.
  if (!text.trim()) return "silent";
  return "said";
}

function latencyRating(seconds) {
  if (seconds < 1.2) return "good";
  if (seconds < 1.5) return "slow";
  return "poor";
}

function createTurnView({ role, startTime, ended }, agentName, readVoiceLevel) {
  const { root, find } = clone(els.turnTemplate);
  const bars = find(".voice");
  let speaker = "Agent";
  find(".name").textContent = agentName;
  if (role === "user") {
    speaker = "You";
    find(".name").textContent = "You";
    root.classList.add("user");
  }
  find(".time").textContent = formatTime(startTime);
  if (ended) bars.remove();
  else animateVoiceBars(bars, readVoiceLevel);
  let shown;

  function update(turn, latency) {
    find(".latency").hidden = latency === undefined;
    if (latency !== undefined) {
      find(".latency").dataset.rating = latencyRating(latency);
      find(".seconds").textContent = `${latency.toFixed(1)}s`;
    }
    // Rebuilding an unchanged turn would close its tool details.
    if (turn === shown) return;
    shown = turn;
    root.dataset.state = turnState(turn);
    find(".words").textContent = turn.text;
    find(".interrupted").hidden = !turn.interrupted;
    find(".ignored").hidden = !turn.ignored;
    find(".tools").replaceChildren(...turn.toolCalls.map(createToolView));
    if (turn.ended) bars.classList.add("leaving");
    if (root.dataset.state === "said") {
      let intro = speaker;
      if (turn.ignored) intro += ", ignored during introduction";
      find(".announcement").textContent = `${intro}: ${turn.text}`;
    }
  }
  return { root, update };
}

/** One call's turns. `voiceLevels` reads how loud each role is right now. */
export function createTranscriptView(agentName, voiceLevels) {
  const root = document.createElement("div");
  root.className = "call";
  const views = new Map();

  function render(turns) {
    turns.forEach((turn, i) => {
      if (!views.has(turn.id)) {
        views.set(turn.id, createTurnView(turn, agentName, voiceLevels[turn.role]));
      }
      const view = views.get(turn.id);
      view.update(turn, responseLatency(turn, turns[i - 1]));
      // Moving only what is out of place keeps focus and animations.
      const current = root.children[i] ?? null;
      if (current !== view.root) root.insertBefore(view.root, current);
    });
    while (root.children.length > turns.length) root.lastElementChild.remove();
  }
  return { root, render };
}
