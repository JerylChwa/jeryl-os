// Choose the date range: 7, 28 or 90 full days, everything, or any two dates.
import type { Summary } from "../api/types";
import { addDays } from "../lib/format";
import s from "./Details.module.css";

const PRESETS = [7, 28, 90] as const;

export function RangePicker({ data, onChange }: { data: Summary; onChange: (start: string, end: string) => void }) {
  const [first, last] = data.available;
  const presetStart = (days: number) => addDays(data.last_full, 1 - days);
  const endsAtLatest = data.range[1] === data.last_full;
  const isAll = endsAtLatest && data.range[0] <= first;

  return (
    <div className={s.picker}>
      <div className={s.seg} role="group">
        {PRESETS.map(d => (
          <button key={d} aria-pressed={endsAtLatest && !isAll && data.range[0] === presetStart(d)}
                  onClick={() => onChange(presetStart(d), data.last_full)}>
            {d} days
          </button>
        ))}
        <button aria-pressed={isAll} onClick={() => onChange(first, data.last_full)}>all</button>
      </div>
      <input type="date" aria-label="From" min={first} max={last} value={data.range[0]}
             onChange={e => e.target.value && onChange(e.target.value, data.range[1])} />
      <span className="muted">to</span>
      <input type="date" aria-label="To" min={first} max={last} value={data.range[1]}
             onChange={e => e.target.value && onChange(data.range[0], e.target.value)} />
    </div>
  );
}
