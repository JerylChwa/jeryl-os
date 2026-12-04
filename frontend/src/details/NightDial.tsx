// Last night on a 24-hour dial: midnight at the top, clockwise. Phone use is
// drawn on the ring, in highlighter from 11pm to 4am; the inner arc is the time
// the phone was down.
import type { Night } from "../api/types";
import { minutes } from "../lib/format";

const C = 210, R = 172, W = 30, TAU = Math.PI * 2;
const LATE: [number, number] = [660, 960];                  // 23:00-04:00, in minutes after noon

const angle = (m: number) => (((m + 720) % 1440) / 1440) * TAU - Math.PI / 2;
const point = (m: number, r: number): [number, number] => [C + r * Math.cos(angle(m)), C + r * Math.sin(angle(m))];

function arc(a: number, b: number, r: number): string {
  if (b - a >= 1439.9) b = a + 1439.9;
  const [x1, y1] = point(a, r), [x2, y2] = point(b, r);
  return `M${x1.toFixed(1)} ${y1.toFixed(1)}A${r} ${r} 0 ${b - a > 720 ? 1 : 0} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}`;
}

/** Split a block at 11pm and 4am so its colour follows the clock. */
function pieces(s: number, e: number): { a: number; b: number; late: boolean }[] {
  const cuts = [s, ...LATE.filter(c => c > s && c < e), e];
  return cuts.slice(0, -1).map((a, i) => ({ a, b: cuts[i + 1], late: a >= LATE[0] && a < LATE[1] }))
    .filter(p => p.b - p.a >= 0.2);
}

const HOUR_LABELS: [string, number][] = [["midnight", 720], ["6am", 1080], ["noon", 0], ["6pm", 360]];

export function NightDial({ night }: { night: Night }) {
  const sleepEnd = night.picked_up ? night.picked_up.m : night.data_end;

  return (
    <svg viewBox="-44 -30 508 480" role="img" aria-label="Phone use over last night, as a 24-hour clock">
      <circle cx={C} cy={C} r={R} fill="none" stroke="var(--tile)" strokeWidth={W} />
      <path d={arc(LATE[0], LATE[1], R)} fill="none" stroke="var(--highlighter)" strokeOpacity={0.15} strokeWidth={W} />

      {Array.from({ length: 24 }, (_, h) => {
        const m = (h * 60 + 720) % 1440, major = h % 6 === 0;
        const [x1, y1] = point(m, R + W / 2 + 4), [x2, y2] = point(m, R + W / 2 + (major ? 14 : 8));
        return <line key={h} x1={x1} y1={y1} x2={x2} y2={y2} stroke="var(--pencil)" strokeOpacity={major ? 0.8 : 0.4} />;
      })}
      {HOUR_LABELS.map(([t, m]) => {
        const [x, y] = point(m, R + W / 2 + 30);
        return <text key={t} x={x} y={y + 4} textAnchor="middle" fontSize={13} fill="var(--pencil)">{t}</text>;
      })}

      {night.blocks.flatMap((b, i) => pieces(b.s, b.e).map((p, j) => (
        <path key={`${i}-${j}`} d={arc(p.a, Math.max(p.b, p.a + 0.6), R)} fill="none" strokeWidth={W}
              stroke={p.late ? "var(--highlighter)" : "var(--pencil)"} strokeOpacity={p.late ? 1 : 0.55}>
          <title>{b.app}</title>
        </path>
      )))}

      {!night.complete && (
        <path d={arc(night.data_end, 1440, R - W / 2 - 12)} fill="none" stroke="var(--pencil)" strokeWidth={3} strokeDasharray="2 5" />
      )}
      {night.put_down && (
        <>
          <path d={arc(night.put_down.m, sleepEnd, R - W / 2 - 12)} fill="none" stroke="var(--leaf)" strokeWidth={6} strokeLinecap="round" />
          <Marker m={night.put_down.m} label={night.put_down.t} />
        </>
      )}

      <text x={C} y={C + 8} textAnchor="middle" style={{ font: "italic 400 46px var(--serif)" }} fill="var(--ink)">
        {minutes(night.late_min) || "0m"}
      </text>
      <text x={C} y={C + 34} textAnchor="middle" fontSize={13} fill="var(--pencil)">after 11pm</text>
    </svg>
  );
}

function Marker({ m, label }: { m: number; label: string }) {
  const [x1, y1] = point(m, R - W / 2 - 2), [x2, y2] = point(m, R + W / 2 + 2), [lx, ly] = point(m, R - W / 2 - 30);
  return (
    <>
      <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="var(--pen)" strokeWidth={2.5} />
      <text x={lx} y={ly + 5} textAnchor="middle" fontSize={14} fontWeight={600} fill="var(--pen)">{label}</text>
    </>
  );
}
