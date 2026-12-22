import { App, applyHostStyleVariables } from "@modelcontextprotocol/ext-apps/app-with-deps";

import { callOutput, endCall, inCall, startCall } from "./call-card.js";
import { els } from "./dom.js";
import { watchMicPermission } from "./microphone.js";
import { drawOrb } from "./orb.js";
import { createSpeechMeter } from "./speech-meter.js";
import { addTooltip } from "./tooltip.js";

const app = new App({ name: "Cartesia Draft Preview", version: "1.0.0" });
/** The latest `preview_agent_draft` result. */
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
  els.link.value = preview.playgroundUrl;
  if (isFirst) {
    const readSpeech = createSpeechMeter();
    drawOrb(els.orb, preview.agentId, () => readSpeech(callOutput()));
  }
}

function showUnavailable() {
  els.preview.hidden = true;
  els.loading.hidden = false;
  els.loading.setAttribute("role", "alert");
  els.loading.textContent = "Couldn't load the draft preview.";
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

function applyTheme() {
  // Change notifications can omit fields, so read the merged context.
  const { theme, styles } = app.getHostContext() ?? {};
  document.documentElement.classList.toggle("dark", theme === "dark");
  if (styles?.variables) applyHostStyleVariables(styles.variables);
}

addTooltip(els.previewBtn, els.previewTip);
for (const button of [els.previewBtn, els.againBtn]) {
  button.addEventListener("click", ({ detail: clickCount }) => {
    // Double-clicking End would land its second click here and start a new call.
    if (clickCount < 2) startCall(preview.agentName, createSession);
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
