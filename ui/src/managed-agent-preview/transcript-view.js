import { els, formatTime } from "./dom.js";
import { responseLatency } from "./transcript.js";

const REST_PX = 5;
const PEAK_PX = 14;
/** The level that fills a bar: the loudest tenth of agent speech sits near 0.3. */
const FULL_VOICE = 0.3;
/** Each bar has its own reach and sway, so the row has a shape and never moves in step. */
const BARS = [
  { reach: 0.7, swayMs: 610 },
  { reach: 1, swayMs: 470 },
  { reach: 0.75, swayMs: 730 },
  { reach: 0.5, swayMs: 530 },
];
const TOOL_TYPES = { system: "System tool", webhook: "Webhook tool", client: "Client tool" };

/** How far a value eases toward its target in `dt`. */
const ease = (dt, duration) => 1 - Math.exp(-dt / duration);

/** Moves a row of four bars with a voice until the row leaves the page. */
function animateVoiceBars(row, readVoiceLevel) {
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const lifts = BARS.map(() => 0);
  let presence = Number(reducedMotion.matches);
  let last = performance.now();

  requestAnimationFrame(function draw(now) {
    if (!row.isConnected) return;
    const dt = Math.min(64, Math.max(0, now - last));
    last = now;
    presence += (1 - presence) * ease(dt, 90);
    const amplitude = Math.min(1, readVoiceLevel() / FULL_VOICE) ** 0.7;
    BARS.forEach(({ reach, swayMs }, i) => {
      let target = amplitude * reach;
      if (!reducedMotion.matches) target *= 0.72 + 0.28 * Math.sin((now / swayMs) * 2 * Math.PI);
      let duration = 140;
      if (target > lifts[i]) duration = 35;
      lifts[i] += (target - lifts[i]) * ease(dt, duration);
      const height = (REST_PX + lifts[i] * (PEAK_PX - REST_PX)) * presence;
      row.children[i].style.height = `${height.toFixed(2)}px`;
    });
    requestAnimationFrame(draw);
  });
  row.addEventListener("animationend", () => row.remove());
}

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

const END_THRESHOLD_PX = 24;

let following = true;
let lastScrollTop = 0;

function setFollowing(next) {
  following = next;
  els.latestBtn.inert = following;
}

function scrollToEnd() {
  if (!following) return;
  els.viewport.scrollTop = els.viewport.scrollHeight;
  lastScrollTop = els.viewport.scrollTop;
}

/** Keeps the newest turn in view until the user scrolls up, and again once they return to the end. */
export function followTranscript() {
  setFollowing(true);
  scrollToEnd();
}

els.viewport.addEventListener("scroll", () => {
  const { scrollHeight, scrollTop, clientHeight } = els.viewport;
  const toEnd = scrollHeight - scrollTop - clientHeight;
  // Shrinking content also moves the view up, but leaves it at the end.
  if (toEnd <= 1) setFollowing(true);
  else if (scrollTop < lastScrollTop) setFollowing(false);
  else if (scrollTop > lastScrollTop && toEnd < END_THRESHOLD_PX) setFollowing(true);
  lastScrollTop = scrollTop;
});
els.latestBtn.addEventListener("click", () => {
  els.viewport.scrollTo({ top: els.viewport.scrollHeight, behavior: "smooth" });
});
new ResizeObserver(scrollToEnd).observe(els.turns);
