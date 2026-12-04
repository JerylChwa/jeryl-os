// Phone details: last night on a dial, then figures and charts for a date range.
// The range lives in the URL (?start=&end=), so reloads and bookmarks keep it.
import { useSearchParams } from "react-router-dom";
import { useSummary } from "../api/hooks";
import type { Summary } from "../api/types";
import { Layout } from "../components/Layout";
import { Section } from "../components/ui";
import { DailyChart, DoomHeatmap, MonthTable, TopApps } from "../details/charts";
import { NightDial } from "../details/NightDial";
import { RangePicker } from "../details/RangePicker";
import { clock12, dateLabel, minutes } from "../lib/format";
import s from "../details/Details.module.css";

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function DetailsPage() {
  const [params, setParams] = useSearchParams();
  const summary = useSummary(params.get("start") ?? undefined, params.get("end") ?? undefined);

  const setRange = (start: string, end: string) => {
    const next = new URLSearchParams(params);
    next.set("start", start);
    next.set("end", end);
    setParams(next, { replace: true });
  };

  if (!summary.data) {
    return (
      <Layout crumb="phone details">
        <p className="muted">{summary.error ? `Couldn't load: ${summary.error.message}` : "Loading…"}</p>
      </Layout>
    );
  }
  const d = summary.data;
  const short = (iso: string) => dateLabel(iso, { day: "numeric", month: "short" });

  return (
    <Layout crumb="phone details" footer={`data up to ${short(d.data_through.slice(0, 10))}, ${d.data_through.slice(11)}`}>
      {d.night && (
        <Section title="last night.">
          <div className={s.night}>
            <NightDial night={d.night} />
            <div>
              <p className="muted">{dateLabel(d.night.date, { weekday: "long", day: "numeric", month: "long" })} night</p>
              <p className={s.headline}>{d.night.put_down ? <>Phone down at {clock12(d.night.put_down.t)}.</> : "No real break overnight."}</p>
              <p>{minutes(d.night.late_min) || "0m"} on the phone after 11pm.</p>
              {d.night.longest && d.night.longest.min >= 15 && (
                <p>Longest stretch: {d.night.longest.s} to {d.night.longest.e}, mostly {d.night.longest.app}.</p>
              )}
              {d.night.picked_up && <p>Picked up again at {clock12(d.night.picked_up.t)}.</p>}
              {!d.night.complete && <p className="muted">Data for this night isn't complete yet.</p>}
            </div>
          </div>
        </Section>
      )}

      <Section title="the numbers." aside={<RangePicker data={d} onChange={setRange} />}>
        <p className="muted">{short(d.range[0])} to {short(d.range[1])}, {d.days} full days, compared with the {d.days} days before.</p>
        <div className={s.figures}>
          <Figure label="doom scrolling a day" value={d.doom} prev={d.doom_prev} days={d.days} />
          <Figure label="phone after 11pm a day" value={d.late} prev={d.late_prev} days={d.days} />
          <Figure label="all screen time a day" value={d.avg} prev={d.avg_prev} days={d.days} />
          <div className={s.figure}><h3>app switches a day</h3><span className={s.big}>{d.pickups ?? "–"}</span></div>
        </div>
      </Section>

      <Section title="every day.">
        <DailyChart days={d.daily} />
        <p className={s.small}>Faded bars are partial days (data starts or ends mid-day) and are left out of averages.</p>
      </Section>

      <div className={s.twoUp}>
        <Section title="apps."><TopApps apps={d.apps} /></Section>
        <Section title="what stands out."><Insights d={d} /></Section>
      </div>

      <Section title="when.">
        <DoomHeatmap grid={d.heatmap} />
        <p className={s.small}>Average minutes of doom scrolling per hour. Highlighted columns are 11pm to 4am.</p>
      </Section>

      <Section title="month by month.">
        <MonthTable months={d.monthly} />
        <p className={s.small}>Your phone only keeps about 4 weeks of history, but jeryl-os saves a copy every day, so this table keeps growing.</p>
      </Section>
    </Layout>
  );
}

/** A big figure with its change against the previous period (less is better for all of these). */
function Figure({ label, value, prev, days }: { label: string; value: number | null; prev: number | null; days: number }) {
  const change = value != null && prev ? Math.round((100 * (value - prev)) / prev) : null;
  return (
    <div className={s.figure}>
      <h3>{label}</h3>
      <span className={s.big}>{minutes(value) || "–"}</span>
      {change != null && (
        <span className={change > 0 ? s.worse : s.better}>
          {change > 0 ? "▲" : "▼"} {Math.abs(change)}% vs the {days} days before
        </span>
      )}
    </div>
  );
}

function Insights({ d }: { d: Summary }) {
  const top = d.apps[0];
  const lateShare = Math.round((100 * (d.late ?? 0)) / Math.max(d.avg ?? 1, 1));
  let peak = { v: 0, w: 0, h: 0 };
  d.heatmap.forEach((row, w) => row.forEach((v, h) => { if (v > peak.v) peak = { v, w, h }; }));

  return (
    <div className={s.insights}>
      {top && <p><b>{top.name}</b> is your biggest app at <b>{minutes(top.min)} a day</b>.</p>}
      <p><b>{lateShare}%</b> of your screen time happens after 11pm ({minutes(d.late) || "0m"} a night).</p>
      <p>Doom scrolling is <b>{minutes(d.doom) || "0m"}</b> of your <b>{minutes(d.avg)}</b> a day.</p>
      {peak.v > 0 && <p>Your heaviest doom-scrolling hour is <b>{WEEKDAYS[peak.w]} {peak.h}:00</b>.</p>}
    </div>
  );
}
