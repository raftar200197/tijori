"use client";

import { FileUp, Link2, StickyNote } from "lucide-react";
import { useCallback, useState, type FormEvent } from "react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { saveItem, type SaveInput } from "@/lib/store/slices/items";
import { Sheet } from "../ui/Sheet";
import { Spinner } from "../ui/Spinner";
import { FilePicker } from "./FilePicker";
import { VoiceNoteButton } from "./VoiceNoteButton";

type Mode = SaveInput["type"];

const MODES: { id: Mode; label: string; icon: typeof FileUp }[] = [
  { id: "file", label: "File", icon: FileUp },
  { id: "text", label: "Text", icon: StickyNote },
  { id: "link", label: "Link", icon: Link2 },
];

const isUrl = (v: string) => {
  try {
    return ["http:", "https:"].includes(new URL(v).protocol);
  } catch {
    return false;
  }
};

export function AddItemSheet({ open, onClose }: { open: boolean; onClose: () => void }) {
  const dispatch = useAppDispatch();
  const saving = useAppSelector((s) => s.items.saving);
  const [mode, setMode] = useState<Mode>("file");
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [url, setUrl] = useState("");
  const [context, setContext] = useState("");
  const [error, setError] = useState<string | null>(null);

  // A spoken note is added after anything already typed.
  const appendContext = useCallback(
    (spoken: string) => setContext((prev) => (prev.trim() ? `${prev.trim()} ${spoken}` : spoken).slice(0, 200)),
    [],
  );

  const reset = () => {
    setFile(null);
    setText("");
    setUrl("");
    setContext("");
    setError(null);
  };

  const buildInput = (): SaveInput | string => {
    if (mode === "file") return file ? { type: "file", file, context } : "Choose a file to save.";
    if (mode === "text") return text.trim() ? { type: "text", text, context } : "Type something to save.";
    return isUrl(url.trim()) ? { type: "link", url, context } : "Enter a valid link starting with http(s)://";
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const input = buildInput();
    if (typeof input === "string") return setError(input);
    setError(null);
    const res = await dispatch(saveItem(input));
    if (saveItem.fulfilled.match(res)) {
      reset();
      onClose();
    }
  };

  return (
    <Sheet open={open} onClose={onClose} title="Save to Tijori">
      <form onSubmit={onSubmit} className="flex flex-col gap-md" noValidate>
        <div role="tablist" aria-label="What are you saving?" className="grid grid-cols-3 gap-1 rounded-full bg-surface p-1">
          {MODES.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={mode === id}
              onClick={() => {
                setMode(id);
                setError(null);
              }}
              className={`flex h-9 items-center justify-center gap-1.5 rounded-full text-body-sm transition-colors ${
                mode === id ? "bg-neutral text-on-surface shadow-sm" : "text-secondary"
              }`}
            >
              <Icon size={15} aria-hidden /> {label}
            </button>
          ))}
        </div>

        {mode === "file" && <FilePicker file={file} onChange={setFile} />}
        {mode === "text" && (
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste or type anything…"
            rows={5}
            aria-label="Text to save"
            className="input h-auto resize-none rounded-lg py-3"
          />
        )}
        {mode === "link" && (
          <input
            type="url"
            inputMode="url"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://"
            aria-label="Link to save"
            className="input"
          />
        )}

        <div className="flex flex-col gap-2">
          <label htmlFor="item-context" className="eyebrow">
            Add context (optional)
          </label>
          <div className="flex items-center gap-2">
            <input
              id="item-context"
              value={context}
              onChange={(e) => setContext(e.target.value)}
              placeholder="Type or tap the mic to speak"
              maxLength={200}
              className="input min-w-0 flex-1"
            />
            <VoiceNoteButton onText={appendContext} />
          </div>
        </div>

        {error && (
          <p role="alert" className="text-body-sm text-error">
            {error}
          </p>
        )}

        <button type="submit" className="btn btn-primary w-full" disabled={saving}>
          {saving ? (
            <>
              <Spinner size={16} label="Saving" /> Saving…
            </>
          ) : (
            "Save"
          )}
        </button>
      </form>
    </Sheet>
  );
}
