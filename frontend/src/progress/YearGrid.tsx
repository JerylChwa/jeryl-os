// The past year, one column per week (like a GitHub contribution graph).
import type { HistoryDay } from "../api/types";
import { dateLabel, dayOfMonth, weekdayIndex } from "../lib/format";
import { toWeeks } from "../lib/progress";
import { levelClass } from "./MonthCalendar";
import type { Hover } from "./ProgressSection";
import s from "./Progress.module.css";

export function YearGrid({ days, onHover }: { days: HistoryDay[]; onHover: (h: Hover) => void }) {
  const weeks = toWeeks(days, weekdayIndex);

  return (
    <div className={s.year}>
      <div className={s.months}>
        {weeks.map((week, c) => <span key={c}>{monthLabel(weeks, week, c)}</span>)}
      </div>
      <div className={s.yearDays}>
        <span /><span>Tue</span><span /><span>Thu</span><span /><span>Sat</span><span />
      </div>
      <div className={s.yearCells}>
        {weeks.map((week, c) =>
          Array.from({ length: 7 }, (_, r) => {
            const day = week[r];
            return day
              ? <i key={day.date} className={`${s.cell} ${levelClass(day)}`}
                   onMouseEnter={e => onHover({ day, anchor: e.currentTarget.getBoundingClientRect() })} />
              : <i key={`${c}-${r}`} className={s.cellOut} />;
          }),
        )}
      </div>
    </div>
  );
}

/**
 * Label the column where a new month starts. Skip a month that only just shows
 * at an edge (first column unless it starts that week; last two columns), so
 * labels don't collide.
 */
function monthLabel(weeks: (HistoryDay | null)[][], week: (HistoryDay | null)[], c: number): string {
  const first = week.find(Boolean);
  if (!first) return "";
  const month = dateLabel(first.date, { month: "short" });
  const prevFirst = c > 0 ? weeks[c - 1].find(Boolean) : null;
  const prev = prevFirst ? dateLabel(prevFirst.date, { month: "short" }) : "";
  const startsHere = c > 0 || dayOfMonth(first.date) <= 7;
  return month !== prev && startsHere && c < weeks.length - 2 ? month : "";
}
