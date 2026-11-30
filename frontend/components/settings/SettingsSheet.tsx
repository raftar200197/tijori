"use client";

import { RotateCcw } from "lucide-react";
import { useState } from "react";
import { api, USE_MOCKS, type LanguageCode } from "@/lib/api";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { fetchItems } from "@/lib/store/slices/items";
import { newSession } from "@/lib/store/slices/retrieve";
import { updateSettings } from "@/lib/store/slices/settings";
import { notify } from "@/lib/store/slices/ui";
import { Sheet } from "../ui/Sheet";
import { Spinner } from "../ui/Spinner";

const LANGUAGES: { code: LanguageCode; label: string }[] = [
  { code: "hi-IN", label: "हिन्दी · Hindi" },
  { code: "en-IN", label: "English" },
  { code: "kn-IN", label: "ಕನ್ನಡ · Kannada" },
  { code: "te-IN", label: "తెలుగు · Telugu" },
];

function Toggle({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string;
  hint: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-sm py-3">
      <span className="flex-1">
        <span className="block text-body-md text-on-surface">{label}</span>
        <span className="text-body-sm text-secondary">{hint}</span>
      </span>
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="peer sr-only"
      />
      <span
        aria-hidden
        className="relative h-6 w-11 shrink-0 rounded-full bg-tertiary transition-colors peer-checked:bg-secondary peer-focus-visible:outline-2 peer-focus-visible:outline-primary after:absolute after:left-0.5 after:top-0.5 after:size-5 after:rounded-full after:bg-neutral after:transition-transform peer-checked:after:translate-x-5"
      />
    </label>
  );
}

export function SettingsSheet({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const dispatch = useAppDispatch();
  const settings = useAppSelector((s) => s.settings.data);
  const [seeding, setSeeding] = useState(false);

  const reseed = async () => {
    setSeeding(true);
    try {
      const res = await api.dev.seed(true);
      dispatch(newSession());
      await dispatch(fetchItems(null));
      dispatch(notify("success", `Demo data loaded: ${res.created} items.`));
    } catch {
      dispatch(notify("error", "Couldn't load demo data."));
    } finally {
      setSeeding(false);
    }
  };

  return (
    <Sheet open={open} onClose={onClose} title="Settings">
      <div className="flex flex-col divide-y divide-tertiary">
        <Toggle
          label="Voice answers"
          hint="Use the mic and hear short spoken answers."
          checked={settings.voice_enabled}
          onChange={(v) => dispatch(updateSettings({ voice_enabled: v }))}
        />
        <Toggle
          label="Show match confidence"
          hint='Show labels like "92% match" on results.'
          checked={settings.show_confidence}
          onChange={(v) => dispatch(updateSettings({ show_confidence: v }))}
        />
        <label className="flex flex-col gap-2 py-3">
          <span className="text-body-md text-on-surface">
            Preferred language
          </span>
          <select
            value={settings.preferred_language ?? ""}
            onChange={(e) =>
              dispatch(
                updateSettings({
                  preferred_language: (e.target.value ||
                    null) as LanguageCode | null,
                }),
              )
            }
            className="input appearance-auto"
          >
            <option value="">Auto-detect</option>
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.label}
              </option>
            ))}
          </select>
        </label>
        {/* /dev/seed needs an admin key, which must never ship in the browser bundle. */}
        {USE_MOCKS && (
          <div className="flex flex-col gap-2 py-3">
            <span className="text-body-md text-on-surface">Demo data</span>
            <span className="text-body-sm text-secondary">
              Reset the vault to the demo items (mock mode).
            </span>
            <button
              type="button"
              className="btn btn-secondary self-start"
              onClick={reseed}
              disabled={seeding}
            >
              {seeding ? <Spinner size={16} /> : <RotateCcw size={16} />} Reset
              demo data
            </button>
          </div>
        )}
      </div>
    </Sheet>
  );
}
