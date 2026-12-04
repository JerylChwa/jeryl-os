// The card shown when hovering a day: which habits were done, missed, or not due.
import type { HistoryItem } from "../api/types";
import { dateLabel, repoName } from "../lib/format";
import type { Hover } from "./day";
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

/** One habit: a mark (✓ done, ✗ missed, ? unknown, – not due) and a short note. */
function Row({ item, label }: { item: HistoryItem; label: string }) {
  const thisWeek = item.daily ? "" : `${item.week_done}/${item.week_target} this week`;
  const [mark, markClass, note] =
    item.v === null ? ["?", s.rest, item.source === "github" ? "not checked yet" : "no phone data"]
    : item.v ? ["✓", s.ok, [thisWeek, repos(item.notes)].filter(Boolean).join(", ")]
    : item.self_reported ? ["✗", s.miss, "ticked by hand, no push"]
    : item.daily ? ["✗", s.miss, ""]
    : ["–", "", thisWeek];

  return (
    <div className={`${s.row} ${mark === "–" ? s.faint : ""}`}>
      <span className={markClass}>{mark}</span>
      <span>{label}{note && <small> {note}</small>}</span>
    </div>
  );
}

/** ["me/app (main)", "me/app (fix)"] -> "app": each repo once. */
const repos = (notes: string[] | null) => [...new Set((notes ?? []).map(repoName))].join(", ");
