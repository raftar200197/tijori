"use client";

import { Eye, EyeOff, Lock } from "lucide-react";
import { useState } from "react";
import type { ItemField } from "@/lib/api";
import { mask } from "@/lib/utils/format";
import { CopyButton } from "../ui/CopyButton";

function FieldRow({ field, onCopied }: { field: ItemField; onCopied?: () => void }) {
  const [revealed, setRevealed] = useState(false);
  const hidden = field.sensitive && !revealed;

  return (
    <div className="flex items-center gap-2 py-2">
      <dt className="w-28 shrink-0 eyebrow !text-label-sm">{field.label}</dt>
      <dd className="flex min-w-0 flex-1 items-center gap-1">
        <span className={`truncate text-body-md text-on-surface ${field.sensitive ? "font-mono" : ""}`}>
          {hidden ? (field.masked_value ?? mask(field.value)) : field.value}
        </span>
        {field.sensitive && (
          <>
            <Lock size={12} className="shrink-0 text-primary" aria-label="Sensitive" />
            <button
              type="button"
              aria-label={revealed ? `Hide ${field.label}` : `Show ${field.label}`}
              onClick={() => setRevealed((r) => !r)}
              className="ml-auto inline-flex size-8 items-center justify-center rounded-full text-secondary hover:bg-tertiary"
            >
              {revealed ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </>
        )}
        <span className={field.sensitive ? "" : "ml-auto"}>
          <CopyButton value={field.value} label={field.label} onCopied={onCopied} />
        </span>
      </dd>
    </div>
  );
}

/** Extracted facts. Sensitive values are masked until revealed and can always be copied. */
export function FieldList({ fields, onCopied }: { fields: ItemField[]; onCopied?: () => void }) {
  if (!fields.length) return null;
  return (
    <dl className="divide-y divide-tertiary">
      {fields.map((f) => (
        <FieldRow key={f.key} field={f} onCopied={onCopied} />
      ))}
    </dl>
  );
}
