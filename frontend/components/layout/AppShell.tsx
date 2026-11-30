"use client";

import { useEffect, useState } from "react";
import { useItemPolling } from "@/hooks/useItemPolling";
import { useNativeShare } from "@/hooks/useNativeShare";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { fetchSettings } from "@/lib/store/slices/settings";
import { VaultView } from "../vault/VaultView";
import { RetrieveView } from "../retrieve/RetrieveView";
import { SettingsSheet } from "../settings/SettingsSheet";
import { Toaster } from "../ui/Toaster";
import { Header } from "./Header";
import { TabBar } from "./TabBar";

/** Full-height, phone-width app frame: header, scrolling tab content, bottom tabs. */
export function AppShell() {
  const dispatch = useAppDispatch();
  const tab = useAppSelector((s) => s.ui.tab);
  const [settingsOpen, setSettingsOpen] = useState(false);

  useItemPolling();
  useNativeShare();

  useEffect(() => {
    dispatch(fetchSettings());
  }, [dispatch]);

  return (
    <div className="flex h-dvh flex-col">
      <div className="mx-auto flex w-full max-w-160 min-h-0 flex-1 flex-col">
        <Header onSettings={() => setSettingsOpen(true)} />
        <main className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
          {tab === "retrieve" ? <RetrieveView /> : <VaultView />}
        </main>
      </div>
      <TabBar />
      <SettingsSheet open={settingsOpen} onClose={() => setSettingsOpen(false)} />
      <Toaster />
    </div>
  );
}
