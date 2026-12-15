import { flushSync } from "react-dom";

/** Crossfade layout changes without animating canvas dimensions or keeping old panels mounted. */
export function transitionLayout(update: () => void) {
  if (!document.documentElement.dataset.desktop || !document.startViewTransition ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    update();
    return;
  }
  document.startViewTransition(() => flushSync(update));
}
