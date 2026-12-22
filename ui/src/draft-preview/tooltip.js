const EDGE_PX = 5;
const GAP_PX = 4;

/** Shows `tip` below `button` on hover and keyboard focus, kept inside the card's frame. */
export function addTooltip(button, tip) {
  const hide = () => tip.classList.remove("open");
  const show = () => {
    const { left, width, bottom } = button.getBoundingClientRect();
    const center = left + width / 2;
    const furthest = innerWidth - tip.offsetWidth - EDGE_PX;
    const tipLeft = Math.max(EDGE_PX, Math.min(center - tip.offsetWidth / 2, furthest));
    tip.style.left = `${tipLeft}px`;
    tip.style.top = `${bottom + GAP_PX}px`;
    tip.style.setProperty("--arrow", `${center - tipLeft}px`);
    tip.classList.add("open");
  };
  button.addEventListener("pointerenter", show);
  button.addEventListener("focus", () => {
    if (button.matches(":focus-visible")) show();
  });
  for (const type of ["pointerleave", "blur", "click"]) button.addEventListener(type, hide);
}
