import type { Item } from "@/lib/api";

export type DayGroup = "Today" | "Yesterday" | "This week" | "Earlier";
const GROUP_ORDER: DayGroup[] = ["Today", "Yesterday", "This week", "Earlier"];

function startOfDay(d: Date) {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
}

export function dayGroup(iso: string, now = new Date()): DayGroup {
  const days = Math.round((startOfDay(now) - startOfDay(new Date(iso))) / 86_400_000);
  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 7) return "This week";
  return "Earlier";
}

/** Groups items (already newest first) into Today / Yesterday / This week / Earlier. */
export function groupByDay(items: Item[]) {
  const groups = new Map<DayGroup, Item[]>();
  for (const item of items) {
    const g = dayGroup(item.created_at);
    groups.set(g, [...(groups.get(g) ?? []), item]);
  }
  return GROUP_ORDER.filter((g) => groups.has(g)).map((label) => ({ label, items: groups.get(label)! }));
}

const timeFmt = new Intl.DateTimeFormat("en-IN", { hour: "numeric", minute: "2-digit" });
const dateFmt = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" });
const fullFmt = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" });

/** Short time for list rows: "3:40 pm" today, "28 Nov" otherwise. */
export function shortTime(iso: string) {
  return dayGroup(iso) === "Today" ? timeFmt.format(new Date(iso)) : dateFmt.format(new Date(iso));
}

export const fullDate = (iso: string) => fullFmt.format(new Date(iso));

/** Masks all but the last 4 characters: ABCPK1234F -> ••••••234F */
export function mask(value: string) {
  if (value.length <= 4) return "••••";
  return "•".repeat(value.length - 4) + value.slice(-4);
}

export const SOURCE_LABEL: Record<string, string> = {
  whatsapp: "WhatsApp",
  email: "Email",
  camera: "Camera",
  app: "Tijori",
};
