// The handwritten notes in the margin. Each one comes from a simple rule on
// real data; when no rule applies, no note is drawn. (Boring mode hides them.)
import { hourOf } from "./format";

/** Header note when it's actually late: "it's 1am, isn't it? ↑". */
export function lateNightNote(now: Date): string | null {
  const h = now.getHours();
  if (h >= 23 || h < 5) return `it's ${h % 12 || 12}${h < 12 ? "am" : "pm"}, isn't it? ↑`;
  return null;
}

/** Next to "Slept early" when a night this week ended after 2am. */
export function lateNightRowNote(days: { put_down: string | null; future: boolean }[]): string | null {
  const late = days.some(d => !d.future && d.put_down && hourOf(d.put_down) >= 2 && hourOf(d.put_down) < 12);
  return late ? "oops →" : null;
}
