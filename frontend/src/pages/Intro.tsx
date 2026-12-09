// The opening lines: what this page is, and a status line with the actions.
import { Link } from "react-router-dom";
import { useRefresh, useWeek } from "../api/hooks";
import { dateLabel } from "../lib/format";
import s from "./Home.module.css";

export function Intro({ onEditHabits }: { onEditHabits: () => void }) {
  const week = useWeek();
  const refresh = useRefresh();
  const through = week.data?.data_through;

  return (
    <>
      <p className={s.lead}>
        <em>Trying to put the phone down before midnight.</em> This page reads my doom scrolling off my iPhone,
        checks GitHub for pushes, and keeps score of everything else.
      </p>
      <div className={s.status}>
        {through && (
          <span>
            <span className={s.live} />
            data up to {dateLabel(through.slice(0, 10), { weekday: "short", day: "numeric", month: "short" })}, {through.slice(11)}
          </span>
        )}
        <button
          className={s.refresh}
          onClick={() => refresh.mutate()}
          disabled={refresh.isPending}
          aria-busy={refresh.isPending}
        >
          <RefreshIcon spinning={refresh.isPending} />
          refresh
        </button>
        <button className="link" onClick={onEditHabits}>edit habits</button>
        <Link to="/details">phone details</Link>
        {refresh.isError && <span className={s.error}>refresh failed: {refresh.error.message}</span>}
      </div>
    </>
  );
}

// A hand-drawn circular arrow; it spins while a refresh is running.
function RefreshIcon({ spinning }: { spinning: boolean }) {
  return (
    <svg className={spinning ? `${s.refreshIcon} ${s.spin}` : s.refreshIcon} viewBox="0 0 16 16" aria-hidden="true">
      <path d="M13.2 8.4a5.2 5.2 0 1 1-1.6-4.1" />
      <path d="M12.1 1.4l-.3 3.2-3.1-.4" />
    </svg>
  );
}
