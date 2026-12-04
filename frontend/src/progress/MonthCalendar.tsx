// The past month as a calendar: one big square per day, greener the more
// habits were done, with one dot per habit.
import type { HistoryDay } from "../api/types";
import { PenNote } from "../components/ui";
import { dayOfMonth, weekdayIndex } from "../lib/format";
import { bestWeek, dotState, level, toWeeks } from "../lib/progress";
import type { Hover } from "./ProgressSection";
import s from "./Progress.module.css";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function levelClass(day: HistoryDay): string {
  const l = level(day);
  return l === null ? s.none : s[`l${l}`];
}

export function MonthCalendar({ days, order, onHover }: {
  days: HistoryDay[];
  order: string[];                              // habit ids, in the order dots are drawn
  onHover: (h: Hover) => void;
}) {
  const weeks = toWeeks(days, weekdayIndex);
  const best = bestWeek(weeks);

  return (
    <div className={s.month}>
      {WEEKDAYS.map(w => <span key={w} className={s.weekday}>{w}</span>)}
      {weeks.flat().map((day, i) =>
        day ? (
          <div
            key={day.date}
            className={`${s.day} ${levelClass(day)}`}
            onMouseEnter={e => onHover({ day, anchor: e.currentTarget.getBoundingClientRect() })}
          >
            <span className={s.dayNum}>{dayOfMonth(day.date)}</span>
            {!day.future && <Dots day={day} order={order} />}
          </div>
        ) : <div key={`pad-${i}`} />,
      )}
      {best !== null && (
        // centred on the best week's row: header (≈26px) + rows of 82px + 8px gap
        <PenNote style={{ left: "calc(100% + 40px)", top: 26 + best * 90 + 30, transform: "rotate(-4deg)" }}>
          ← best week so far
        </PenNote>
      )}
    </div>
  );
}

function Dots({ day, order }: { day: HistoryDay; order: string[] }) {
  const items = [...day.items].sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
  return (
    <span className={s.dots}>
      {items.map(i => <i key={i.id} className={s[dotState(i)]} />)}
    </span>
  );
}
