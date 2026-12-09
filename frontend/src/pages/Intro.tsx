// The opening lines: what this page is, and a status line with the actions.
import { useRefresh } from "../api/hooks";
import s from "./Home.module.css";

export function Intro({ onEditHabits }: { onEditHabits: () => void }) {
  const refresh = useRefresh();

  return (
    <>
      <p className={s.lead}>
        <em>Trying to put the phone down before midnight.</em> I tick off my habits here, GitHub
        fills in the coding, and this page keeps score.
      </p>
      <div className={s.status}>
        <button
          className={s.refresh}
          onClick={() => refresh.mutate()}
          disabled={refresh.isPending}
          aria-busy={refresh.isPending}
          title="Check GitHub for new pushes"
        >
          <RefreshIcon spinning={refresh.isPending} />
          refresh
        </button>
        <button className="link" onClick={onEditHabits}>edit habits</button>
        {refresh.isError && <span className={s.error}>refresh failed: {refresh.error.message}</span>}
      </div>
    </>
  );
}

// A hand-drawn circular arrow; it spins while GitHub is being checked.
function RefreshIcon({ spinning }: { spinning: boolean }) {
  return (
    <svg className={spinning ? `${s.refreshIcon} ${s.spin}` : s.refreshIcon} viewBox="0 0 16 16" aria-hidden="true">
      <path d="M13.2 8.4a5.2 5.2 0 1 1-1.6-4.1" />
      <path d="M12.1 1.4l-.3 3.2-3.1-.4" />
    </svg>
  );
}
