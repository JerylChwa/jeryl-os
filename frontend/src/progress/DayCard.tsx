// The card shown when hovering a day: which habits were done, missed, or not due.
import type { HistoryItem } from "../api/types";
import { dateLabel, repoName } from "../lib/format";
import type { Hover } from "./ProgressSection";
import s from "./Progress.module.css";

const WIDTH = 230;

export function DayCard({ hover, labels }: { hover: Hover; labels: Record<string, string> }) {
  const { day, anchor } = hover;
  // centred above the square, kept on screen; below it if there's no room above
  const left = Math.min(innerWidth - WIDTH - 8, Math.max(8, anchor.left + anchor.width / 2 - WIDTH / 2));
  const above = anchor.top > 220;
  const style = above
    ? { left, bottom: innerHeight - anchor.top + 8, width: WIDTH }
    : { left, top: anchor.bottom + 8, width: WIDTH };

  return (
    <div className={s.dayCard} style={style} role="tooltip">
      <b>{dateLabel(day.date, { weekday: "short", day: "numeric", month: "short", year: "numeric" })}</b>
      {day.items.length === 0 && <small>No habits yet</small>}
      {day.items.map(i => <Row key={i.id} item={i} label={labels[i.id] ?? i.id} />)}
    </div>
  );
}

function Row({ item, label }: { item: HistoryItem; label: string }) {
  const week = item.daily ? null : <small> {item.week_done}/{item.week_target} this week</small>;

  if (item.v === null)
    return <div className={s.row}><span className={s.rest}>?</span><span>{label} <small>{item.source === "github" ? "not checked yet" : "no phone data"}</small></span></div>;
  if (item.v)
    return <div className={s.row}><span className={s.ok}>✓</span><span>{label}{week}{item.notes && <small> {item.notes.map(repoName).join(", ")}</small>}</span></div>;
  if (item.self_reported)
    return <div className={s.row}><span className={s.miss}>✗</span><span>{label} <small>ticked by hand, no push</small></span></div>;
  if (item.daily)
    return <div className={s.row}><span className={s.miss}>✗</span><span>{label}</span></div>;
  return <div className={`${s.row} ${s.faint}`}><span>–</span><span>{label}{week}</span></div>;
}
