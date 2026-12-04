// Shared by the month calendar and the year grid: a day square's colour, and
// what hovering one reports up to the progress section.
import type { HistoryDay } from "../api/types";
import { level } from "../lib/progress";
import s from "./Progress.module.css";

/** The day being hovered, and where its square is on screen (to place the card). */
export interface Hover { day: HistoryDay; anchor: DOMRect }

/** CSS class for how green a day is (l0-l4), or "none" if nothing was expected. */
export function levelClass(day: HistoryDay): string {
  const l = level(day);
  return l === null ? s.none : s[`l${l}`];
}
