// The week as a table: one column per day, one row per thing tracked.
//   Doom scrolling, and after 11pm: highlighter marks, stronger with more time.
//   Auto habits (slept early, coding): a readout, filled in from the phone or GitHub.
//   Other habits: circles you click to tick.
import type { Week, WeekDay, WeekHabit } from "../api/types";
import { PenNote } from "../components/ui";
import { clock12, dateLabel, minutes } from "../lib/format";
import { lateNightRowNote } from "../lib/penNotes";
import { AutoCell } from "./AutoCell";
import { TickButton } from "./TickButton";
import s from "./Week.module.css";

export function WeekBoard({ week }: { week: Week }) {
  const { days, today } = week;
  const cell = (d: WeekDay, content: React.ReactNode) => (
    <td key={d.date} className={d.date === today ? s.today : undefined}>{content}</td>
  );
  const knownDoom = days.filter(d => d.doom_min != null);
  const knownLate = days.filter(d => d.doom_late_min != null);
  const sum = (xs: WeekDay[], f: (d: WeekDay) => number | null) => xs.reduce((a, d) => a + (f(d) ?? 0), 0);

  return (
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
        <tr>
          <th scope="row">Doom scrolling<small>from your phone</small></th>
          {days.map(d => cell(d, <Highlight min={d.doom_min} full={300} />))}
          <td className={s.wk}>{knownDoom.length ? minutes(sum(knownDoom, d => d.doom_min)) : "·"}</td>
        </tr>
        <tr className={s.sub}>
          <th scope="row">after 11pm</th>
          {days.map(d => cell(d, <Highlight min={d.doom_late_min} full={120} />))}
          <td className={s.wk}>{knownLate.length ? minutes(sum(knownLate, d => d.doom_late_min)) : "·"}</td>
        </tr>
        {week.habits.map(h => <HabitRow key={h.id} habit={h} week={week} cell={cell} />)}
      </tbody>
    </table>
  );
}

function HabitRow({ habit: h, week, cell }: {
  habit: WeekHabit;
  week: Week;
  cell: (d: WeekDay, content: React.ReactNode) => React.ReactNode;
}) {
  const note = h.source === "phone" ? lateNightRowNote(week.days) : null;

  return (
    <tr>
      <th scope="row" className={s.habit}>
        {note && <PenNote style={{ right: "calc(100% + 14px)", top: 10, transform: "rotate(3deg)" }}>{note}</PenNote>}
        {h.label}
        {h.source && <span className={s.auto} title={`Filled in automatically from your ${h.source === "github" ? "GitHub pushes" : "phone"}. Can't be ticked by hand.`}>auto</span>}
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
  if (h.source === "phone") return `${often(h.per_week)}, phone down by ${clock12(week.slept_early_by)}`;
  if (h.source === "github") {
    const gh = week.sources.github;
    if (!gh.configured) return <span className={s.warn}>GitHub not connected</span>;
    if (gh.error) return <span className={s.warn} title={gh.error}>GitHub check failed</span>;
    return `${often(h.per_week)}, a push to GitHub`;
  }
  return often(h.per_week);
}

/** Doom minutes as a highlighter mark; `full` minutes is full strength. */
function Highlight({ min, full }: { min: number | null; full: number }) {
  if (min == null) return <span className="muted">·</span>;
  const strength = Math.round(15 + 70 * Math.min(1, min / full));
  return <span className={s.hl} style={{ "--a": `${strength}%` } as React.CSSProperties}>{min === 0 ? "0" : minutes(min)}</span>;
}
