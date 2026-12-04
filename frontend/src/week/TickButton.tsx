// A habit you tick by hand. The circle fills straight away; the server is
// updated in the background and the page reloads the week once it answers.
import { useEffect, useState } from "react";
import { useSetTick } from "../api/hooks";
import type { WeekDay, WeekHabit } from "../api/types";
import { dateLabel } from "../lib/format";
import s from "./Week.module.css";

export function TickButton({ habit, day, today }: { habit: WeekHabit; day: WeekDay; today: string }) {
  const saved = !!habit.days[day.date];
  const [shown, setShown] = useState(saved);
  const setTick = useSetTick();

  useEffect(() => setShown(saved), [saved]);     // follow the server once it answers

  if (day.future) return <span className={`${s.tick} ${s.future}`} />;

  // a daily habit's past day left unticked: still tickable, but reads as missed
  const missed = !shown && habit.per_week === 7 && day.date < today;
  const toggle = () => {
    const done = !shown;
    setShown(done);
    setTick.mutate({ date: day.date, habit: habit.id, done }, {
      onError: e => {
        setShown(!done);
        alert(`Couldn't save that tick: ${e.message}`);
      },
    });
  };

  return (
    <button
      className={`${s.tick} ${shown ? s.on : ""} ${missed ? s.missed : ""}`}
      aria-pressed={shown}
      aria-label={`${habit.label}, ${dateLabel(day.date, { weekday: "long", day: "numeric", month: "long" })}`}
      onClick={toggle}
    >
      {shown ? "✓" : ""}
    </button>
  );
}
