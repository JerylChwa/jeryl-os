// The charts on the details page, drawn as plain SVG and HTML.
import type { DailyTotal, Summary } from "../api/types";
import { minutes } from "../lib/format";
import s from "./Details.module.css";

/** Category colours come from the design tokens (--cat-games etc.). */
export const CATEGORIES = ["Games", "Social", "Messaging", "Career", "Browsing", "Music", "Utility", "Productivity", "Other"];
export const catColour = (c: string) => `var(--cat-${(CATEGORIES.includes(c) ? c : "Other").toLowerCase()})`;
const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** Screen time per day, stacked by category. Partial days are faded. */
export function DailyChart({ days }: { days: DailyTotal[] }) {
  const W = 880, H = 240, left = 34, bottom = 22;
  const n = days.length, bw = (W - left) / Math.max(n, 1), labelEvery = Math.max(1, Math.ceil(n / 8));
  const max = Math.max(600, ...days.map(d => d.total));
  const y = (v: number) => H - bottom - (v / max) * (H - bottom - 8);
  const pad = Math.min(2, bw / 6);

  return (
    <>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" className={s.chart}>
        {Array.from({ length: Math.floor(max / 120) + 1 }, (_, i) => i * 2).map(h => (
          <g key={h}>
            <line x1={left} x2={W} y1={y(h * 60)} y2={y(h * 60)} stroke="var(--rule)" />
            <text x={0} y={y(h * 60) + 3}>{h}h</text>
          </g>
        ))}
        {days.map((d, i) => {
          let base = 0;
          const x = left + i * bw;
          const last = i === n - 1;
          return (
            <g key={d.date} opacity={d.partial ? 0.35 : 1}>
              {CATEGORIES.map(c => {
                const v = d.cats[c] ?? 0;
                if (!v) return null;
                const rect = <rect key={c} x={x + pad} y={y(base + v)} width={bw - 2 * pad} height={y(base) - y(base + v)} fill={catColour(c)} />;
                base += v;
                return rect;
              })}
              <rect x={x} y={y(d.total)} width={bw} height={y(0) - y(d.total)} fill="transparent">
                <title>{`${d.date}${d.partial ? " (partial day)" : ""}\nTotal ${minutes(d.total)}\nAfter 11pm ${minutes(d.late) || "0m"}\nSwitches ${d.pickups}`}</title>
              </rect>
              {(n - 1 - i) % labelEvery === 0 && (
                <text x={last ? W : x + bw / 2} y={H - 6} textAnchor={last ? "end" : "middle"}>{d.date.slice(5)}</text>
              )}
            </g>
          );
        })}
      </svg>
      <div className={s.legend}>
        {CATEGORIES.map(c => <span key={c}><i style={{ background: catColour(c) }} />{c}</span>)}
      </div>
    </>
  );
}

/** Average minutes a day per app, longest first. */
export function TopApps({ apps }: { apps: Summary["apps"] }) {
  const max = Math.max(1, ...apps.map(a => a.min));
  return (
    <div className={s.apps}>
      {apps.map(a => (
        <div key={a.name} className={s.appRow}>
          <span>{a.name}</span>
          <div className={s.track}><i style={{ width: `${(100 * a.min) / max}%`, background: catColour(a.cat) }} /></div>
          <span className={s.num}>{minutes(a.min)}</span>
        </div>
      ))}
    </div>
  );
}

/** Weekday × hour grid of doom scrolling; 11pm-4am in highlighter. */
export function DoomHeatmap({ grid }: { grid: number[][] }) {
  const W = 880, cw = (W - 34) / 24, ch = 24, H = 7 * ch + 20;
  const max = Math.max(1, ...grid.flat());
  const late = (h: number) => h >= 23 || h < 4;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" className={s.chart}>
      {grid.map((row, w) => (
        <g key={w}>
          <text x={0} y={w * ch + 16}>{WEEKDAYS[w]}</text>
          {row.map((v, h) => (
            <rect key={h} x={34 + h * cw} y={w * ch + 2} width={cw - 2} height={ch - 3} rx={3}
                  fill={late(h) ? "var(--highlighter)" : "var(--pen)"} fillOpacity={0.05 + (v / max) * 0.95}>
              <title>{`${WEEKDAYS[w]} ${h}:00, ${v} min`}</title>
            </rect>
          ))}
        </g>
      ))}
      {Array.from({ length: 8 }, (_, i) => i * 3).map(h => <text key={h} x={34 + h * cw} y={H - 2}>{h}:00</text>)}
    </svg>
  );
}

export function MonthTable({ months }: { months: Summary["monthly"] }) {
  return (
    <table className={s.months}>
      <thead>
        <tr><th>month</th><th>a day</th><th>after 11pm</th><th>switches a day</th><th>top app</th></tr>
      </thead>
      <tbody>
        {months.map(m => (
          <tr key={m.month}>
            <td>{m.month}{m.days < 20 && <span className="muted"> ({m.days}d)</span>}</td>
            <td>{minutes(m.avg_total)}</td>
            <td>{minutes(m.avg_late) || "0m"}</td>
            <td>{m.avg_pickups}</td>
            <td>{m.top_app}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
