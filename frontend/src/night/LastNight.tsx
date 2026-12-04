// "last night." — when the phone went down and came back up, and a strip from
// 6pm to noon with phone use marked in highlighter.
import { useSummary } from "../api/hooks";
import type { Night } from "../api/types";
import { Section } from "../components/ui";
import { clock12, dateLabel, minutes } from "../lib/format";
import s from "./LastNight.module.css";

// Night times are minutes after 12:00 noon; the strip runs 6pm (360) to noon (1440).
const FROM = 360, TO = 1440;
const pct = (m: number) => (100 * (Math.min(TO, Math.max(FROM, m)) - FROM)) / (TO - FROM);
const HOURS = ["6pm", "9pm", "midnight", "3am", "6am", "9am", "noon"];

export function LastNight() {
  const night = useSummary().data?.night;
  if (!night) return null;

  return (
    <Section title="last night." aside={<span className="muted">{dateLabel(night.date, { weekday: "long", day: "numeric", month: "short" })} night</span>}>
      <p className={s.headline}><Headline night={night} /></p>
      <div className={s.strip} role="img" aria-label="Phone use from 6pm to noon">
        {night.blocks.filter(b => b.e > FROM).map((b, i) => (
          <i key={i} title={b.app} style={{ left: `${pct(b.s)}%`, width: `${Math.max(0.3, pct(b.e) - pct(b.s))}%` }} />
        ))}
        {!night.complete && <span className={s.noData} style={{ left: `${pct(night.data_end)}%` }} />}
        {night.put_down && <span className={s.down} style={{ left: `${pct(night.put_down.m)}%` }} />}
      </div>
      <div className={s.hours}>{HOURS.map(h => <span key={h}>{h}</span>)}</div>
      <p className="muted" style={{ fontSize: 14 }}>
        {minutes(night.late_min) || "0m"} on the phone after 11pm
        {night.longest && night.longest.min >= 15 && <>; longest stretch {night.longest.s} to {night.longest.e}</>}.
        {!night.complete && " Data for this night isn't complete yet."}
      </p>
    </Section>
  );
}

function Headline({ night }: { night: Night }) {
  const { put_down, picked_up } = night;
  if (!put_down) return <>No real break overnight.</>;
  return (
    <>
      Phone down at <b>{clock12(put_down.t)}</b>
      {picked_up ? <>, picked up at <b>{clock12(picked_up.t)}</b>. <span className="muted">{minutes(Math.round(picked_up.m - put_down.m))} off.</span></> : "."}
    </>
  );
}
