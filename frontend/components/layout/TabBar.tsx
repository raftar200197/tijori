"use client";

import { Inbox, Mic } from "lucide-react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { setTab, type Tab } from "@/lib/store/slices/ui";
import { withViewTransition } from "@/lib/utils/viewTransition";

const TABS: { id: Tab; label: string; icon: typeof Mic }[] = [
  { id: "retrieve", label: "Retrieve", icon: Mic },
  { id: "vault", label: "Vault", icon: Inbox },
];

export function TabBar() {
  const dispatch = useAppDispatch();
  const active = useAppSelector((s) => s.ui.tab);

  return (
    <nav aria-label="Main" className="border-t border-tertiary bg-neutral pb-[env(safe-area-inset-bottom)]">
      <ul className="mx-auto grid max-w-[640px] grid-cols-2">
        {TABS.map(({ id, label, icon: Icon }) => {
          const current = active === id;
          return (
            <li key={id}>
              <button
                type="button"
                aria-current={current ? "page" : undefined}
                onClick={() => !current && withViewTransition(() => dispatch(setTab(id)))}
                className={`flex h-16 w-full flex-col items-center justify-center gap-1 transition-colors ${
                  current ? "text-on-surface" : "text-secondary/70 hover:text-secondary"
                }`}
              >
                <Icon size={22} strokeWidth={current ? 2.25 : 1.75} aria-hidden />
                <span className="font-mono text-label-sm uppercase">{label}</span>
                <span className={`h-0.5 w-6 rounded-full transition-colors ${current ? "bg-primary" : "bg-transparent"}`} />
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
