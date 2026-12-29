import check from "lucide-static/icons/check.svg?raw";
import chevron from "lucide-static/icons/chevron-down.svg?raw";
import warning from "lucide-static/icons/circle-alert.svg?raw";
import external from "lucide-static/icons/external-link.svg?raw";
import headphones from "lucide-static/icons/headphones.svg?raw";
import micMuted from "lucide-static/icons/mic-off.svg?raw";
import mic from "lucide-static/icons/mic.svg?raw";
import endCall from "lucide-static/icons/phone-off.svg?raw";

const ICONS = { check, chevron, warning, external, headphones, micMuted, mic, endCall };

/** The card's elements, by ID. */
export const els = Object.fromEntries(
  [...document.querySelectorAll("[id]")].map((node) => [node.id, node]),
);

for (const root of [document, els.turnTemplate.content, els.toolTemplate.content]) {
  for (const slot of root.querySelectorAll("[data-icon]")) {
    const svg = ICONS[slot.dataset.icon];
    const icon = new DOMParser().parseFromString(svg, "image/svg+xml").documentElement;
    icon.setAttribute("class", slot.getAttribute("class") ?? "");
    slot.replaceWith(icon);
  }
}

export function formatTime(seconds) {
  return `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}
