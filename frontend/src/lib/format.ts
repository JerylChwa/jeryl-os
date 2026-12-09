// Formatting helpers shared by every page.
import type { ISODate } from "../api/types";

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
