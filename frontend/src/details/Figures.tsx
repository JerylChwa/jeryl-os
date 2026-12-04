// The headline figures for the chosen range, each against the same number of
// days before it. Less is better for all of them.
import type { Summary } from "../api/types";
import { minutes } from "../lib/format";
import s from "./Details.module.css";

export function Figures({ d }: { d: Summary }) {
  return (
    <div className={s.figures}>
      <Figure label="doom scrolling a day" value={d.doom} before={d.doom_prev} days={d.days} />
      <Figure label="phone after 11pm a day" value={d.late} before={d.late_prev} days={d.days} />
      <Figure label="all screen time a day" value={d.avg} before={d.avg_prev} days={d.days} />
      <div>
        <h3>app switches a day</h3>
        <span className={s.big}>{d.pickups ?? "–"}</span>
      </div>
    </div>
  );
}

function Figure({ label, value, before, days }: { label: string; value: number | null; before: number | null; days: number }) {
  const change = value != null && before ? Math.round((100 * (value - before)) / before) : null;
  return (
    <div>
      <h3>{label}</h3>
      <span className={s.big}>{minutes(value) || "–"}</span>
      {change != null && (
        <span className={change > 0 ? s.worse : s.better}>
          {change > 0 ? "▲" : "▼"} {Math.abs(change)}% vs the {days} days before
        </span>
      )}
    </div>
  );
}
