/** A stand-in for a chat app: shows one card with sample data. Run it with `npm run dev`. */
import { AppBridge, PostMessageTransport } from "@modelcontextprotocol/ext-apps/app-bridge";

import { callTool, SAMPLES } from "./samples.ts";

const form = document.querySelector<HTMLFormElement>("#options")!;
const slot = document.querySelector<HTMLElement>("#card")!;
const picker = form.elements.namedItem("card") as HTMLSelectElement;
for (const name of Object.keys(SAMPLES)) picker.add(new Option(name));

for (const [name, value] of new URLSearchParams(location.search)) {
  const field = form.elements.namedItem(name);
  if (field instanceof HTMLSelectElement || field instanceof HTMLInputElement) field.value = value;
}

let bridge: AppBridge | undefined;

async function show() {
  const options = Object.fromEntries(new FormData(form)) as Record<string, string>;
  history.replaceState(null, "", `?${new URLSearchParams(options)}`);
  await bridge?.close();

  const { card = "", theme = "light", result = "success", width = "640" } = options;
  const frame = document.createElement("iframe");
  frame.style.width = `${width}px`;
  frame.style.colorScheme = theme;
  frame.allow = "microphone; clipboard-write";
  slot.replaceChildren(frame);

  bridge = new AppBridge(
    null,
    { name: "dev-host", version: "1.0.0" },
    { openLinks: {}, downloadFile: {}, serverTools: {} },
    { hostContext: { theme: theme as "light" | "dark" } },
  );
  bridge.oncalltool = callTool;
  bridge.onopenlink = async ({ url }) => {
    console.info("Open link", url);
    return {};
  };
  bridge.ondownloadfile = async (file) => {
    console.info("Download", file);
    return {};
  };
  bridge.addEventListener("sizechange", ({ height }) => {
    if (height) frame.style.height = `${height}px`;
  });
  const current = bridge;
  bridge.addEventListener("initialized", () => {
    const sample = SAMPLES[card];
    if (!sample) return;
    void current.sendToolInput({ arguments: sample.input });
    if (result === "success") void current.sendToolResult(sample.result);
    if (result === "cancelled") void current.sendToolCancelled({ reason: "Cancelled by the user" });
    if (result === "error") {
      void current.sendToolResult({
        isError: true,
        content: [{ type: "text", text: "Voice not found." }],
      });
    }
  });
  await bridge.connect(new PostMessageTransport(frame.contentWindow!, frame.contentWindow!));
  frame.src = `/${card}.html`;
}

form.addEventListener("change", show);
void show();
