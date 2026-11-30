"use client";

import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";

interface SheetProps {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
}

/** Browsers that can't animate a dialog out of the top layer (Firefox, Safari) need a manual exit. */
function supportsTopLayerExit() {
  return CSS.supports("overlay", "auto");
}

async function animatedClose(dialog: HTMLDialogElement) {
  if (!supportsTopLayerExit()) {
    dialog.setAttribute("data-closing", "");
    const anims = dialog.getAnimations({ subtree: true });
    await Promise.race([Promise.allSettled(anims.map((a) => a.finished)), new Promise((r) => setTimeout(r, 400))]);
    dialog.removeAttribute("data-closing");
  }
  dialog.close();
}

/** Bottom sheet on phones, centered card on wider screens. Built on native <dialog>. */
export function Sheet({ open, onClose, title, children, footer }: SheetProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) animatedClose(dialog);
  }, [open]);

  // Light dismiss for browsers without `closedby` support.
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || "closedBy" in HTMLDialogElement.prototype) return;
    let downOutside = false;
    const outside = (e: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    const down = (e: PointerEvent) => (downOutside = outside(e));
    const up = (e: PointerEvent) => downOutside && outside(e) && onClose();
    dialog.addEventListener("pointerdown", down);
    dialog.addEventListener("pointerup", up);
    return () => {
      dialog.removeEventListener("pointerdown", down);
      dialog.removeEventListener("pointerup", up);
    };
  }, [onClose]);

  return (
    <dialog
      ref={ref}
      className="sheet"
      aria-labelledby={titleId}
      {...({ closedby: "any" } as object)}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClose={() => open && onClose()}
    >
      <div className="flex max-h-[88dvh] flex-col">
        <header className="flex items-center justify-between gap-sm border-b border-tertiary px-md py-sm">
          <h1 id={titleId} className="truncate font-display text-[22px] font-semibold text-on-surface">
            {title}
          </h1>
          <button type="button" onClick={onClose} aria-label="Close" className="btn btn-secondary size-10 p-0">
            <X size={18} />
          </button>
        </header>
        <div className="flex-1 overflow-y-auto px-md py-md">{children}</div>
        {footer && (
          <footer className="flex flex-wrap gap-sm border-t border-tertiary px-md py-sm pb-[max(12px,env(safe-area-inset-bottom))]">
            {footer}
          </footer>
        )}
      </div>
    </dialog>
  );
}
