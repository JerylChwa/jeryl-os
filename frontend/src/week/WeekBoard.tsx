// The week as a table: one column per day, one row per habit.
//   Coding: a readout, filled in from GitHub.
//   Other habits: circles you click to tick.
import type { Week, WeekDay, WeekHabit } from "../api/types";
import { dateLabel } from "../lib/format";
import { AutoCell } from "./AutoCell";
import { TickButton } from "./TickButton";
import s from "./Week.module.css";

export function WeekBoard({ week }: { week: Week }) {
  const { days, today } = week;
  const cell = (d: WeekDay, content: React.ReactNode) => (
    <td key={d.date} className={d.date === today ? s.today : undefined}>{content}</td>
  );

  return (
    <div className={s.boardWrap}>
    <table className={s.board}>
      <colgroup>
        <col className={s.labelCol} />
        {days.map(d => <col key={d.date} />)}
        <col className={s.weekCol} />
      </colgroup>
      <thead>
        <tr>
          <th />
          {days.map(d => (
            <th key={d.date} scope="col" className={d.date === today ? s.today : undefined}>
              {dateLabel(d.date, { weekday: "short" })}<b>{Number(d.date.slice(8))}</b>
            </th>
          ))}
          <th scope="col">week</th>
        </tr>
      </thead>
      <tbody>
        {week.habits.map(h => <HabitRow key={h.id} habit={h} week={week} cell={cell} />)}
      </tbody>
    </table>
    </div>
  );
}

function HabitRow({ habit: h, week, cell }: {
  habit: WeekHabit;
  week: Week;
  cell: (d: WeekDay, content: React.ReactNode) => React.ReactNode;
}) {
  return (
    <tr>
      <th scope="row" className={s.habit}>
        {h.label}
        {h.source && <span className={s.auto} title="Filled in automatically from your GitHub pushes. Can't be ticked by hand.">auto</span>}
        <small>{describe(h, week)}</small>
      </th>
      {week.days.map(d => cell(d, d.date < h.created && h.days[d.date] == null ? null
        : h.source ? <AutoCell habit={h} day={d} today={week.today} />
        : <TickButton habit={h} day={d} today={week.today} />))}
      <td className={`${s.wk} ${h.hit ? s.hit : ""}`} title={`${h.done} done, target ${h.target} this week`}>
        {h.done}/{h.target}
      </td>
    </tr>
  );
}

const often = (n: number) => (n === 7 ? "every day" : `${n}× a week`);

function describe(h: WeekHabit, week: Week): React.ReactNode {
  if (h.source === "github") {
    const gh = week.sources.github;
    if (!gh.configured) return <span className={s.warn}>GitHub not connected</span>;
    if (gh.error) return <span className={s.warn} title={gh.error}>GitHub check failed</span>;
    return `${often(h.per_week)}, a push to GitHub`;
  }
  return often(h.per_week);
}
