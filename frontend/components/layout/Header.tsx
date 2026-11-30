"use client";

import { Settings, SquarePen } from "lucide-react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { newSession } from "@/lib/store/slices/retrieve";
import { withViewTransition } from "@/lib/utils/viewTransition";
import { IconButton } from "../ui/IconButton";

interface HeaderProps {
  onSettings: () => void;
}

export function Header({ onSettings }: HeaderProps) {
  const dispatch = useAppDispatch();
  const tab = useAppSelector((s) => s.ui.tab);
  const hasTurns = useAppSelector((s) => s.retrieve.turns.length > 0);

  return (
    <header className="sticky top-0 z-10 flex items-center gap-1 border-b border-tertiary/70 bg-neutral/90 px-4 pb-2 pt-[max(8px,env(safe-area-inset-top))] backdrop-blur">
      <p className="flex-1 font-display text-[26px] font-black tracking-tight text-on-surface">
        Tijori<span className="text-primary">.</span>
      </p>
      {tab === "retrieve" && hasTurns && (
        <IconButton label="New conversation" onClick={() => withViewTransition(() => dispatch(newSession()))}>
          <SquarePen size={20} />
        </IconButton>
      )}
      <IconButton label="Settings" onClick={onSettings}>
        <Settings size={20} />
      </IconButton>
    </header>
  );
}
