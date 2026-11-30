"use client";

import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { useEffect, useRef } from "react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { dismissToast, type Toast } from "@/lib/store/slices/ui";

const ICONS = { success: CheckCircle2, error: AlertCircle, info: Info };
const TONE = { success: "text-success", error: "text-error", info: "text-secondary" };
const DURATION = { success: 3500, info: 3500, error: 6000 };

function ToastItem({ toast }: { toast: Toast }) {
  const dispatch = useAppDispatch();
  const ref = useRef<HTMLLIElement>(null);
  const Icon = ICONS[toast.tone];

  // Auto-dismiss, paused while the toast has focus or hover.
  useEffect(() => {
    let timer = setTimeout(() => dispatch(dismissToast(toast.id)), DURATION[toast.tone]);
    const el = ref.current;
    const pause = () => clearTimeout(timer);
    const resume = () => (timer = setTimeout(() => dispatch(dismissToast(toast.id)), 1500));
    el?.addEventListener("pointerenter", pause);
    el?.addEventListener("focusin", pause);
    el?.addEventListener("pointerleave", resume);
    el?.addEventListener("focusout", resume);
    return () => {
      clearTimeout(timer);
      el?.removeEventListener("pointerenter", pause);
      el?.removeEventListener("focusin", pause);
      el?.removeEventListener("pointerleave", resume);
      el?.removeEventListener("focusout", resume);
    };
  }, [dispatch, toast]);

  return (
    <li
      ref={ref}
      className="pointer-events-auto flex animate-fade-up items-center gap-sm rounded-lg border border-tertiary bg-neutral px-4 py-3 text-body-sm text-on-surface shadow-[0_6px_24px_rgb(10_7_8/0.08)]"
    >
      <Icon size={18} className={`shrink-0 ${TONE[toast.tone]}`} aria-hidden />
      <p className="flex-1">{toast.message}</p>
      <button
        type="button"
        aria-label="Dismiss notification"
        onClick={() => dispatch(dismissToast(toast.id))}
        className="rounded-full p-1 text-secondary hover:bg-surface"
      >
        <X size={16} />
      </button>
    </li>
  );
}

/** Notification region. A manual popover keeps toasts above page content. */
export function Toaster() {
  const toasts = useAppSelector((s) => s.ui.toasts);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || !("showPopover" in el)) return;
    // Re-show so the newest toast is on top of any open sheet.
    if (el.matches(":popover-open")) el.hidePopover();
    if (toasts.length) el.showPopover();
  }, [toasts]);

  return (
    <div ref={ref} popover="manual" className="toaster" role="region" aria-label="Notifications">
      <ul aria-live="polite" className="flex flex-col gap-2">
        {toasts.map((t) => (
          <ToastItem key={t.id} toast={t} />
        ))}
      </ul>
    </div>
  );
}
