// "what stands out.": a few plain sentences read off the summary.
import type { Summary } from "../api/types";
import { minutes } from "../lib/format";
import s from "./Details.module.css";

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function Insights({ d }: { d: Summary }) {
  const top = d.apps[0];
  const lateShare = d.avg ? Math.round((100 * (d.late ?? 0)) / d.avg) : 0;
  const peak = busiestHour(d.heatmap);

  return (
    <div className={s.insights}>
      {top && <p><b>{top.name}</b> is your biggest app at <b>{minutes(top.min)} a day</b>.</p>}
      <p><b>{lateShare}%</b> of your screen time happens after 11pm ({minutes(d.late) || "0m"} a night).</p>
      <p>Doom scrolling is <b>{minutes(d.doom) || "0m"}</b> of your <b>{minutes(d.avg)}</b> a day.</p>
      {peak && <p>Your heaviest doom-scrolling hour is <b>{WEEKDAYS[peak.weekday]} {peak.hour}:00</b>.</p>}
    </div>
  );
}

/** The weekday and hour with the most doom scrolling, or null if there's none. */
function busiestHour(heatmap: number[][]): { weekday: number; hour: number } | null {
  let best = { minutes: 0, weekday: 0, hour: 0 };
  heatmap.forEach((row, weekday) => row.forEach((m, hour) => {
    if (m > best.minutes) best = { minutes: m, weekday, hour };
  }));
  return best.minutes > 0 ? best : null;
}
