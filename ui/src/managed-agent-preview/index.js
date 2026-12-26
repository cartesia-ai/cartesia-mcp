import { App, applyHostStyleVariables } from "@modelcontextprotocol/ext-apps/app-with-deps";

import { callOutput, endCall, inCall, startCall } from "./call-card.js";
import { els } from "./dom.js";
import { micIsAllowed, requestMic, watchMicPermission } from "./microphone.js";
import { drawOrb } from "./orb.js";

const TOOLTIP_EDGE_PX = 5;
const TOOLTIP_GAP_PX = 4;

const app = new App({ name: "Cartesia Managed Agent preview", version: "1.0.0" });
/** The latest `preview_agent` result. */
let preview;

function showPreview({ isError, structuredContent, _meta }) {
  if (isError || !structuredContent) {
    showUnavailable();
    return;
  }
  const isFirst = !preview;
  preview = { ...structuredContent, ..._meta };
  els.loading.hidden = true;
  els.preview.hidden = false;
  els.micAgent.textContent = preview.agentName;
  els.name.textContent = preview.agentName;
  els.name.title = preview.agentName;
  if (isFirst) drawOrb(els.orb, preview.agentId, callOutput);
}

function showUnavailable() {
  els.preview.hidden = true;
  els.loading.hidden = false;
  els.loading.setAttribute("role", "alert");
  els.loading.textContent = "Couldn't load the agent preview.";
}

/** What an API error means to the user, or nothing if it isn't about their agent or key. */
function describeApiError(text = "") {
  const { status, title, message } = JSON.parse(text.match(/\{"status".*\}/s)?.[0] ?? "{}");
  if (status === 401) {
    return "Your Cartesia API key isn’t valid. Update it in your app’s MCP settings.";
  }
  // Errors without a title are worded for the coding agent.
  if (title) return message ?? title;
  return "";
}

async function createSession() {
  const request = app.callServerTool(
    {
      name: "preview_agent",
      arguments: {
        agent_id: preview.agentId,
        config_overrides: preview.configOverrides,
        dynamic_variables: preview.dynamicVariables,
        start_call: true,
      },
    },
    // The host may ask the user to approve this first.
    { timeout: 300_000 },
  );
  const result = await request.catch(() => ({ isError: true }));
  if (result.isError) throw new Error(describeApiError(result.content?.[0]?.text));
  return result._meta.session.url;
}

async function openPlayground() {
  els.openBtn.disabled = true;
  els.openFailed.hidden = true;
  const result = await app
    .openLink({ url: preview.playgroundUrl })
    .catch(() => ({ isError: true }));
  els.openFailed.hidden = !result.isError;
  els.openBtn.disabled = false;
}

async function copyLink() {
  let label = "Copied";
  try {
    await navigator.clipboard.writeText(preview.playgroundUrl);
  } catch {
    label = "Couldn’t copy";
  }
  els.copyBtn.textContent = label;
  els.copyStatus.textContent = label;
  setTimeout(() => {
    els.copyBtn.textContent = "Copy link";
    els.copyStatus.textContent = "";
  }, 2000);
}

function applyTheme() {
  // Change notifications can omit fields, so read the merged context.
  const { theme, styles } = app.getHostContext() ?? {};
  document.documentElement.classList.toggle("dark", theme === "dark");
  if (styles?.variables) applyHostStyleVariables(styles.variables);
}

/** Shows `tip` below `button` on hover and keyboard focus, kept inside the card's frame. */
function addTooltip(button, tip) {
  const hide = () => tip.classList.remove("open");
  const show = () => {
    const { left, width, bottom } = button.getBoundingClientRect();
    const center = left + width / 2;
    const furthest = innerWidth - tip.offsetWidth - TOOLTIP_EDGE_PX;
    const tipLeft = Math.max(TOOLTIP_EDGE_PX, Math.min(center - tip.offsetWidth / 2, furthest));
    tip.style.left = `${tipLeft}px`;
    tip.style.top = `${bottom + TOOLTIP_GAP_PX}px`;
    tip.style.setProperty("--arrow", `${center - tipLeft}px`);
    tip.classList.add("open");
  };
  button.addEventListener("pointerenter", show);
  button.addEventListener("focus", () => {
    if (button.matches(":focus-visible")) show();
  });
  for (const type of ["pointerleave", "blur", "click"]) button.addEventListener(type, hide);
}

addTooltip(els.previewBtn, els.previewTip);
for (const button of [els.previewBtn, els.againBtn]) {
  button.addEventListener("click", async ({ detail: clickCount }) => {
    // Double-clicking End would land its second click here and start a new call.
    if (clickCount > 1) return;
    if (micIsAllowed() || (await requestMic())) startCall(preview.agentName, createSession);
  });
}
els.openBtn.addEventListener("click", openPlayground);
els.copyBtn.addEventListener("click", copyLink);
window.addEventListener("pagehide", endCall);

app.addEventListener("toolresult", showPreview);
app.addEventListener("hostcontextchanged", applyTheme);
app.onteardown = async () => {
  endCall();
  return {};
};
void watchMicPermission(inCall);
await app.connect().catch(showUnavailable);
applyTheme();
