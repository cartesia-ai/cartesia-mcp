import { createVoiceBars } from "./voice-bars.js";

const TOOL_TYPES = { system: "System tool", webhook: "Webhook tool", client: "Client tool" };

export function formatTime(seconds) {
  return `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}

export function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function icon(id, className = "") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", className);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#${id}`);
  svg.append(use);
  return svg;
}

function valueText(value) {
  if (typeof value === "string") return value;
  return JSON.stringify(value);
}

function toolLine(call) {
  const summary = element("summary", "detail");
  const details = element("dl", "detail");
  const addRow = (label, value, className = "mono") =>
    details.append(element("dt", "", label), element("dd", className, value));

  if (TOOL_TYPES[call.type]) addRow("Type", TOOL_TYPES[call.type], "");
  const sent = Object.entries(call.arguments).map(([key, value]) => `${key}: ${valueText(value)}`);
  addRow("Sent", sent.join("\n") || "Nothing");
  const line = element("details", "tool", summary, details);
  if (call.is_error) {
    line.classList.add("failed");
    addRow("Failed with", call.result || "No details");
    summary.append(icon("warning"), element("span", "tool-name", call.name));
    summary.append(element("span", "sr-only", ", failed"));
  } else {
    addRow("Got back", call.result);
    summary.append(icon("check"), element("span", "tool-name", call.name));
  }
  summary.append(icon("chevron", "chevron"));
  return line;
}

function bubble(turn) {
  if (!turn.ended && !turn.text) {
    const dots = element("span", "dots", ...[0, 1, 2].map(() => element("span", "")));
    if (turn.role === "user") dots.setAttribute("aria-hidden", "true");
    else dots.setAttribute("aria-label", "Agent is speaking");
    return element("div", "bubble", dots);
  }
  let speaker = "Agent";
  if (turn.role === "user") speaker = "You";
  if (turn.ignored) speaker += ", ignored during introduction";
  const text = element("p", "", element("span", "sr-only", `${speaker}: `), turn.text);
  if (!turn.ended) {
    // Screen readers announce the final text instead.
    text.setAttribute("aria-hidden", "true");
    text.append(element("span", "caret"));
  }
  return element("div", "bubble", text);
}

function meta(turn, latency) {
  const row = element("span", "meta detail", formatTime(turn.startTime));
  if (latency !== undefined) {
    const dot = element("span", "latency");
    dot.style.background = "var(--destructive)";
    if (latency < 1.5) dot.style.background = "var(--latency-slow)";
    if (latency < 1.2) dot.style.background = "var(--latency-ok)";
    row.append(element("span", "", "·"), dot, `${latency.toFixed(1)}s`);
  }
  if (turn.interrupted) row.append(element("span", "", "· Interrupted"));
  if (turn.ignored) row.append(element("span", "", "· Ignored during introduction"));
  row.setAttribute("aria-hidden", "true");
  return row;
}

/** A turn as a chat bubble, with bars that follow the voice while it is being spoken. */
export function createTurnView(agentName, readLevel) {
  const root = element("div", "turn");
  let bars;
  let streaming;

  function update(turn, latency) {
    if (!turn.ended && streaming) {
      streaming.data = turn.text;
      return;
    }
    let name = agentName;
    if (turn.role === "user") {
      name = "You";
      root.classList.add("user");
    }
    const speaker = element("span", "speaker detail", element("span", "", name));
    speaker.setAttribute("aria-hidden", "true");
    if (!turn.ended) bars ??= createVoiceBars(readLevel);
    if (bars) speaker.append(bars);

    // A turn that only called a tool says nothing, so it has no bubble.
    const parts = [speaker];
    if (!turn.ended || turn.text.trim()) parts.push(bubble(turn));
    root.replaceChildren(...parts, meta(turn, latency), ...turn.toolCalls.map(toolLine));
    streaming = undefined;
    if (!turn.ended && turn.text) streaming = root.querySelector("p").childNodes[1];

    if (turn.ended && bars) {
      const leaving = bars;
      bars = undefined;
      leaving.classList.add("leaving");
      setTimeout(() => leaving.remove(), 200);
    }
  }
  return { root, update };
}
