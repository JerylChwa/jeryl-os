// "this week." — a sentence summing up the week, then the board.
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
      <p className={s.hint}>Click a circle to tick a habit. Coding (marked auto) fills in from GitHub.</p>
    </Section>
  );
}

function Summary({ w, isCurrent }: { w: Week; isCurrent: boolean }) {
  if (!w.habits.length) return <>No habits yet: add one with edit habits.</>;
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
