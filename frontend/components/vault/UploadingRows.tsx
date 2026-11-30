import { Spinner } from "../ui/Spinner";

/** Placeholder rows for saves still uploading (e.g. a file shared from another app). */
export function UploadingRows({ uploads }: { uploads: { id: string; name: string }[] }) {
  if (!uploads.length) return null;
  return (
    <ul aria-live="polite" className="flex flex-col">
      {uploads.map((u) => (
        <li key={u.id} className="flex animate-fade-up items-center gap-sm rounded-lg px-2 py-2.5">
          <span className="flex size-14 shrink-0 items-center justify-center rounded-md bg-surface">
            <Spinner size={18} label="Uploading" />
          </span>
          <span className="flex min-w-0 flex-1 flex-col gap-1">
            <span className="truncate text-body-md font-medium text-on-surface">{u.name}</span>
            <span className="text-body-sm text-secondary">Uploading…</span>
          </span>
        </li>
      ))}
    </ul>
  );
}
