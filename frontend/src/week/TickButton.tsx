// A habit you tick by hand. While the save is on its way the circle already
// shows the new state; once the server answers, the week reloads with it.
import { useState } from "react";
import { useSetTick } from "../api/hooks";
import type { WeekDay, WeekHabit } from "../api/types";
import { dateLabel } from "../lib/format";
import s from "./Week.module.css";

export function TickButton({ habit, day, today }: { habit: WeekHabit; day: WeekDay; today: string }) {
  const setTick = useSetTick();
  // A one-shot class that plays the fill animation, only when *you* tick it on
  // (not on page load, and not when it reloads already ticked from the server).
  const [pop, setPop] = useState(false);
  if (day.future) return <span className={`${s.tick} ${s.future}`} />;

  const done = setTick.isPending ? setTick.variables.done : !!habit.days[day.date];
  // a daily habit left unticked on a past day: still tickable, but reads as missed
  const missed = !done && habit.per_week === 7 && day.date < today;
  const toggle = () => {
    if (!done) setPop(true);
    setTick.mutate(
      { date: day.date, habit: habit.id, done: !done },
      { onError: e => alert(`Couldn't save that tick: ${e.message}`) },
    );
  };

  return (
    <button
      className={`${s.tick} ${done ? s.on : ""} ${missed ? s.missed : ""} ${pop ? s.pop : ""}`}
      aria-pressed={done}
      aria-label={`${habit.label}, ${dateLabel(day.date, { weekday: "long", day: "numeric", month: "long" })}`}
      onClick={toggle}
      onAnimationEnd={() => setPop(false)}
      disabled={setTick.isPending}
    >
      {done ? <span className={s.check}>✓</span> : ""}
    </button>
  );
}
