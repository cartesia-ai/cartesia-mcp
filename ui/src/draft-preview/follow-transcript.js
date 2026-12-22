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
