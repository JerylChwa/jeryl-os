// How green a day is, and what each habit dot shows. Pure functions, tested in
// progress.test.ts.
import type { HistoryDay, HistoryItem } from "../api/types";

export type Level = 0 | 1 | 2 | 3 | 4;

/**
 * 0-4, or null when nothing was expected that day.
 *
 * Expected = the daily habits we have data for, plus any weekly habit done that
 * day. Weekly habits add green on days they're done but never count against a
 * day without them (a 4-a-week gym habit shouldn't make three days look bad).
 * Full green (4) only when nothing expected was missed.
 */
export function level(day: HistoryDay): Level | null {
  const known = day.items.filter(i => i.v !== null);
  const done = known.filter(i => i.v).length;
  const expected = known.filter(i => i.daily).length + known.filter(i => !i.daily && i.v).length;
  if (expected === 0) return null;
  if (done === 0) return 0;
  if (done >= expected) return 4;
  return Math.min(3, Math.max(1, Math.ceil((4 * done) / expected))) as Level;
}

export type DotState = "done" | "missed" | "rest";

/** done: filled dot. missed: a daily habit not done (ring). rest: not due, or no data (faint). */
export function dotState(item: HistoryItem): DotState {
  if (item.v) return "done";
  if (item.v === false && item.daily) return "missed";
  return "rest";
}

/** Split days into Monday-first weeks, padding the first week with nulls. */
export function toWeeks<T extends { date: string }>(days: T[], weekdayOf: (iso: string) => number): (T | null)[][] {
  if (!days.length) return [];
  const cells: (T | null)[] = [...Array(weekdayOf(days[0].date)).fill(null), ...days];
  const weeks: (T | null)[][] = [];
  for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));
  return weeks;
}

/**
 * Index of the clearly best week (highest total level), for the "best week so
 * far" note. null when there's no single best week, or it isn't any good.
 */
export function bestWeek(weeks: (HistoryDay | null)[][]): number | null {
  const scores = weeks.map(w => w.reduce((sum, d) => sum + (d ? level(d) ?? 0 : 0), 0));
  const top = Math.max(...scores);
  if (top < 8 || scores.filter(s => s === top).length > 1) return null;   // 8: two full-green days' worth
  return scores.indexOf(top);
}
