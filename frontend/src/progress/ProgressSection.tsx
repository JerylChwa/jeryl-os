// "progress." — the past month as a big calendar, or the past year as a grid,
// with each habit's hit rate underneath. Hover a day for what was done.
import { useState } from "react";
import { useHistory } from "../api/hooks";
import type { HistoryDay } from "../api/types";
import { Section, Segmented } from "../components/ui";
import { level } from "../lib/progress";
import { DayCard } from "./DayCard";
import { HitRates } from "./HitRates";
import { MonthCalendar } from "./MonthCalendar";
import { YearGrid } from "./YearGrid";
import s from "./Progress.module.css";

type View = "month" | "year";
const DAYS: Record<View, number> = { month: 30, year: 371 };   // 371 = 53 whole weeks

function initialView(): View {
  const v = new URLSearchParams(location.search).get("progress") ?? localStorage.getItem("pview");
  return v === "year" ? "year" : "month";
}

export interface Hover { day: HistoryDay; anchor: DOMRect }

export function ProgressSection() {
  const [view, setView] = useState<View>(initialView);
  const [hover, setHover] = useState<Hover | null>(null);
  const history = useHistory(DAYS[view]);

  const choose = (v: View) => {
    setView(v);
    localStorage.setItem("pview", v);
  };

  const viewSwitch = (
    <Segmented
      value={view}
      onChange={choose}
      options={[{ value: "month", label: "past month" }, { value: "year", label: "past year" }]}
    />
  );

  if (!history.data) {
    return (
      <Section title="progress." aside={viewSwitch}>
        <div className={s.card}><p className="muted">{history.error ? `Couldn't load: ${history.error.message}` : "Loading…"}</p></div>
      </Section>
    );
  }

  const { days, habits } = history.data;
  const order = habits.map(h => h.id);
  const labels = Object.fromEntries(habits.map(h => [h.id, h.label]));
  const scored = days.filter(d => level(d) !== null && d.items.some(i => i.daily));
  const perfect = scored.filter(d => level(d) === 4).length;

  return (
    <Section title="progress." aside={viewSwitch}>
      <div className={s.card} onMouseLeave={() => setHover(null)}>
        {view === "month"
          ? <MonthCalendar days={days} order={order} onHover={setHover} />
          : <YearGrid days={days} onHover={setHover} />}
        <div className={s.cardFoot}>
          <span>
            {scored.length
              ? <>every daily habit done on <b>{perfect} of {scored.length}</b> days</>
              : "no habit data in this period yet"}
          </span>
          <Legend />
        </div>
      </div>
      <HitRates habits={habits} />
      <p className={s.note}>
        Full green means every daily habit was done. Weekly habits, like Gym, add green on the days you do them
        but don't count against the days you don't.
        {view === "month" && " Dots are your habits in order: filled done, ring missed."} Hover a day for names.
      </p>
      {hover && <DayCard hover={hover} labels={labels} />}
    </Section>
  );
}

function Legend() {
  return (
    <span className={s.legend}>
      less {[0, 1, 2, 3, 4].map(l => <i key={l} className={s[`l${l}`]} />)} more
    </span>
  );
}
