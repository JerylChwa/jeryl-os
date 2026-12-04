// "this week." — a sentence summing up the week, then the board.
// The week shown lives in the URL (?week=YYYY-MM-DD), so reloads keep it.
import { useSearchParams } from "react-router-dom";
import { useWeek } from "../api/hooks";
import type { Week } from "../api/types";
import { Section } from "../components/ui";
import { addDays, dateLabel, minutes } from "../lib/format";
import { WeekBoard } from "./WeekBoard";
import s from "./Week.module.css";

export function WeekSection() {
  const [params, setParams] = useSearchParams();
  const start = params.get("week") ?? undefined;
  const week = useWeek(start);

  const go = (monday?: string) => {
    const next = new URLSearchParams(params);
    if (monday) next.set("week", monday);
    else next.delete("week");
    setParams(next, { replace: true });
  };

  if (!week.data) {
    return (
      <Section title="this week.">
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
      <span>{range}</span>
      <button className="link" onClick={() => go(addDays(w.start, 7))} disabled={isCurrent} aria-label="Next week">›</button>
      {!isCurrent && <button className="link" onClick={() => go()}>this week</button>}
    </span>
  );

  return (
    <Section title={isCurrent ? "this week." : "that week."} aside={nav}>
      <p className={s.summary}><Summary w={w} isCurrent={isCurrent} /></p>
      <WeekBoard week={w} />
      <p className={s.hint}>Click a circle to tick a habit. Rows marked auto fill in by themselves.</p>
    </Section>
  );
}

function Summary({ w, isCurrent }: { w: Week; isCurrent: boolean }) {
  const known = w.days.filter(d => d.doom_min != null);
  if (!known.length) return <>No phone data for this week.</>;
  const total = known.reduce((sum, d) => sum + (d.doom_min ?? 0), 0);
  const full = known.filter(d => !d.partial);
  const perDay = full.length ? Math.round(full.reduce((sum, d) => sum + (d.doom_min ?? 0), 0) / full.length) : null;
  const nights = w.days.filter(d => d.slept_early != null);
  const early = nights.filter(d => d.slept_early).length;
  const hits = w.habits.filter(h => h.hit).length;

  return (
    <>
      <b>{minutes(total)}</b> of doom scrolling {isCurrent ? "so far" : "that week"}
      {perDay != null && <>, about <b>{minutes(perDay)}</b> a full day</>}.
      {nights.length > 0 && <> Slept early on <b>{early} of {nights.length}</b> nights.</>}
      {w.habits.length > 0 && <> Habit targets hit{isCurrent ? " so far" : ""}: <b>{hits} of {w.habits.length}</b>.</>}
    </>
  );
}
