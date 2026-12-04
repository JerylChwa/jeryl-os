// A day of an automatic habit: ✓ or ✗ with a short caption. Not clickable.
//   slept early: ✓/✗ and the phone-down time
//   coding:      ✓ and the repo pushed to, ✗ "no push", or "not yet" today
import type { WeekDay, WeekHabit } from "../api/types";
import { clock12, dateLabel, repoName } from "../lib/format";
import s from "./Week.module.css";

export function AutoCell({ habit, day, today }: { habit: WeekHabit; day: WeekDay; today: string }) {
  const v = habit.days[day.date];
  const when = dateLabel(day.date, { weekday: "long", day: "numeric", month: "long" });

  if (habit.source === "phone") {
    if (v == null) return <span className="muted">·</span>;
    return <Readout mark={v ? "✓" : "✗"} done={v} caption={clock12(day.put_down) || "no break"}
                    title={`${habit.label}, ${when}: phone down ${clock12(day.put_down) || "never"}`} />;
  }

  // github
  const pushes = habit.notes[day.date];
  if (v && pushes) {
    const repos = [...new Set(pushes.map(repoName))];
    const caption = repos[0] + (repos.length > 1 ? ` +${repos.length - 1}` : "");
    return <Readout mark="✓" done caption={caption} title={`Pushed to ${pushes.join(", ")}`} />;
  }
  if (habit.self_reported.includes(day.date))
    return <Readout mark="✓" faint caption="by hand" title="Ticked by hand before GitHub took over. Not counted." />;
  if (v === false && day.date < today)
    return habit.per_week === 7 ? <Readout mark="✗" caption="no push" title={`No push on ${when}`} /> : <span className="muted">·</span>;
  if (v === false && day.date === today) return <Readout mark="·" caption="not yet" title="No push yet today" />;
  return <span className="muted" title={v === null && !day.future ? "GitHub not checked yet" : undefined}>·</span>;
}

function Readout({ mark, caption, title, done = false, faint = false }: {
  mark: string; caption: string; title: string; done?: boolean; faint?: boolean;
}) {
  return (
    <div className={`${s.readout} ${faint ? s.faint : ""}`} title={title} aria-label={title}>
      <b className={done ? s.yes : undefined}>{mark}</b>
      <small>{caption}</small>
    </div>
  );
}
