// The week: a sentence summing it up, then the board, with ‹ › to move between weeks.
// The week shown lives in the URL (?week=YYYY-MM-DD), so reloads keep it.
import { useSearchParams } from "react-router-dom";
import { useWeek } from "../api/hooks";
import type { Week } from "../api/types";
import { Section } from "../components/ui";
import { addDays, dateLabel } from "../lib/format";
import { WeekBoard } from "./WeekBoard";
import s from "./Week.module.css";

export function WeekSection() {
  const [params, setParams] = useSearchParams();
  const start = params.get("week") ?? undefined;
  const week = useWeek(start);

  const go = (monday: string) => {
    const next = new URLSearchParams(params);
    next.set("week", monday);
    setParams(next, { replace: true });
  };

  if (!week.data) {
    return (
      <Section>
        <p className="muted">{week.error ? `Couldn't load this week: ${week.error.message}` : "Loading…"}</p>
      </Section>
    );
  }

  const w = week.data;
  const isCurrent = w.days.some(d => d.date === w.today);
  const range = `${dateLabel(w.days[0].date, { day: "numeric", month: "short" })} – ${dateLabel(w.days[6].date, { day: "numeric", month: "short" })}`;

  const nav = (
    <span className={s.nav}>
      <button className="link" onClick={() => go(addDays(w.start, -7))} aria-label="Previous week">‹</button>
      <span className={s.range}>{range}</span>
      <button className="link" onClick={() => go(addDays(w.start, 7))} disabled={isCurrent} aria-label="Next week">›</button>
    </span>
  );

  return (
    <Section aside={<><p className={s.summary}><Summary w={w} isCurrent={isCurrent} /></p>{nav}</>}>
      <WeekBoard week={w} />
    </Section>
  );
}

function Summary({ w, isCurrent }: { w: Week; isCurrent: boolean }) {
  if (!w.habits.length) return <>No habits tracked {isCurrent ? "this" : "that"} week.</>;
  const hits = w.habits.filter(h => h.hit).length;
  const slept = w.habits.find(h => h.id === "slept_early");
  const past = w.days.filter(d => !d.future).length;

  return (
    <>
      {slept && <>Slept early on <b>{slept.done} of {past}</b> {past === 1 ? "night" : "nights"}{isCurrent ? " so far" : ""}. </>}
      Habit targets hit{isCurrent ? " so far" : ""}: <b>{hits} of {w.habits.length}</b>.
    </>
  );
}
