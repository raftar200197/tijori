import { flushSync } from "react-dom";

/**
 * Runs a state update inside the View Transitions API when available.
 * flushSync makes React commit synchronously so the browser snapshots the new DOM.
 * Browsers without support just apply the update.
 */
export function withViewTransition(update: () => void) {
  // Hidden tabs don't render frames, so the transition would only time out.
  if (typeof document === "undefined" || !document.startViewTransition || document.hidden) {
    update();
    return;
  }
  const t = document.startViewTransition(() => flushSync(update));
  // An aborted or skipped animation is harmless (the DOM update still applies), so don't surface it.
  t.ready.catch(() => {});
  t.finished.catch(() => {});
}
