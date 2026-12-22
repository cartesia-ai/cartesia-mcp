import { els } from "./dom.js";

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

/** Keeps the newest turn in view until the user scrolls up. */
export function followTranscript() {
  setFollowing(true);
  scrollToEnd();
}

els.viewport.addEventListener("scroll", () => {
  const { scrollHeight, scrollTop, clientHeight } = els.viewport;
  // New text can arrive before an auto-scroll's event, so only scrolling up stops following.
  if (scrollHeight - scrollTop - clientHeight < END_THRESHOLD_PX) setFollowing(true);
  else if (scrollTop < lastScrollTop) setFollowing(false);
  lastScrollTop = scrollTop;
});
els.latestBtn.addEventListener("click", () => {
  els.viewport.scrollTo({ top: els.viewport.scrollHeight, behavior: "smooth" });
});
new ResizeObserver(scrollToEnd).observe(els.turns);
