"use client";

import { FileUp, X } from "lucide-react";
import { useId, useState } from "react";
import { ACCEPT_ATTR, ALLOWED_LABEL, formatBytes, validateFile } from "@/lib/utils/files";

interface FilePickerProps {
  file: File | null;
  onChange: (file: File | null) => void;
}

/** Tap-to-pick (or drag-and-drop) file field with type and size checks. */
export function FilePicker({ file, onChange }: FilePickerProps) {
  const id = useId();
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  const pick = (f: File | undefined) => {
    if (!f) return;
    const problem = validateFile(f);
    setError(problem);
    onChange(problem ? null : f);
  };

  if (file) {
    return (
      <div className="flex animate-fade-up items-center gap-sm rounded-lg border border-tertiary bg-surface px-4 py-3">
        <FileUp size={18} className="text-secondary" aria-hidden />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-body-md text-on-surface">{file.name}</span>
          <span className="text-body-sm text-secondary">{formatBytes(file.size)}</span>
        </span>
        <button type="button" aria-label="Remove file" onClick={() => onChange(null)} className="rounded-full p-1.5 hover:bg-tertiary">
          <X size={16} />
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      <label
        htmlFor={id}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          pick(e.dataTransfer.files[0]);
        }}
        className={`flex cursor-pointer flex-col items-center gap-2 rounded-lg border border-dashed px-4 py-md text-center transition-colors ${
          dragging ? "border-secondary bg-surface" : "border-tertiary hover:border-secondary"
        }`}
      >
        <FileUp size={22} aria-hidden />
        <span className="text-body-md text-on-surface">Choose a file</span>
        <span className="text-body-sm text-secondary">{ALLOWED_LABEL} · up to 5 MB</span>
      </label>
      <input
        id={id}
        type="file"
        accept={ACCEPT_ATTR}
        className="sr-only"
        aria-describedby={error ? `${id}-err` : undefined}
        onChange={(e) => {
          pick(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      {error && (
        <p id={`${id}-err`} role="alert" className="text-body-sm text-error">
          {error}
        </p>
      )}
    </div>
  );
}
