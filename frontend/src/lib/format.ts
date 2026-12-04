// Formatting helpers shared by every page.
import type { ISODate } from "../api/types";

/** 135 -> "2h 15m", 42 -> "42m", null -> "". */
export function minutes(m: number | null | undefined): string {
  if (m == null) return "";
  if (m < 60) return `${m}m`;
  return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`;
}

/** "00:00" -> "midnight", "1:12" -> "1:12am", "23:40" -> "11:40pm". */
export function clock12(t: string | null | undefined): string {
  if (!t) return "";
  const [h, m] = t.split(":").map(Number);
  if (h === 0 && m === 0) return "midnight";
  return `${h % 12 || 12}:${String(m).padStart(2, "0")}${h < 12 ? "am" : "pm"}`;
}

/** Hour of a "H:MM" clock time, for rules like "after 2am". */
export const hourOf = (t: string) => Number(t.split(":")[0]);

// Dates are calendar dates with no time zone, so format them as UTC.
const asDate = (iso: ISODate) => new Date(iso + "T00:00:00Z");

export function dateLabel(iso: ISODate, opts: Intl.DateTimeFormatOptions): string {
  return asDate(iso).toLocaleDateString("en-GB", { timeZone: "UTC", ...opts });
}

export function addDays(iso: ISODate, n: number): ISODate {
  const d = asDate(iso);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/** 0 = Monday ... 6 = Sunday. */
export const weekdayIndex = (iso: ISODate) => (asDate(iso).getUTCDay() + 6) % 7;

export const dayOfMonth = (iso: ISODate) => Number(iso.slice(8));

/** "owner/repo (branch)" -> "repo". */
export const repoName = (note: string) => note.replace(/^[^/]+\//, "").replace(/ \(.*\)$/, "");
