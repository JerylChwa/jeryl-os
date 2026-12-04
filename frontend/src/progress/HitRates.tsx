// Each habit's hit rate over the period: days for daily habits, weeks that
// reached the target for weekly ones.
import type { HabitRate } from "../api/types";
import { Bar } from "../components/ui";
import s from "./Progress.module.css";

export function HitRates({ habits }: { habits: HabitRate[] }) {
  return (
    <div className={s.rates}>
      {habits.map(h => (
        <div key={h.id} className={s.rate}>
          <h3>{h.label}</h3>
          <span className={s.rateBig}>{h.of ? h.hit : "–"}</span>
          <p>{caption(h)}</p>
          <Bar value={h.of ? h.hit / h.of : 0} />
        </div>
      ))}
    </div>
  );
}

function caption(h: HabitRate): string {
  if (!h.of) return h.unit === "weeks" ? "no full week yet" : "no data yet";
  return h.unit === "days" ? `of ${h.of} days` : `of ${h.of} weeks on target`;
}
