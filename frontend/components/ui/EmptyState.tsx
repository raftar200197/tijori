import type { ReactNode } from "react";

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  body?: string;
  action?: ReactNode;
}

export function EmptyState({ icon, title, body, action }: EmptyStateProps) {
  return (
    <div className="flex animate-fade-up flex-col items-center gap-sm px-md py-lg text-center">
      <span className="flex size-12 items-center justify-center rounded-full bg-surface text-secondary">{icon}</span>
      <p className="font-display text-[22px] font-semibold text-on-surface">{title}</p>
      {body && <p className="max-w-xs text-body-sm text-secondary">{body}</p>}
      {action}
    </div>
  );
}
