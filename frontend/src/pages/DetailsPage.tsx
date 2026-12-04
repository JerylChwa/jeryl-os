// Phone details: last night, then figures and charts for a date range.
// The range lives in the URL (?start=&end=), so reloads and bookmarks keep it.
import { useSearchParams } from "react-router-dom";
import { useSummary } from "../api/hooks";
import { Layout } from "../components/Layout";
import { Section } from "../components/ui";
import { DailyChart, DoomHeatmap, MonthTable, TopApps } from "../details/charts";
import { Figures } from "../details/Figures";
import { Insights } from "../details/Insights";
import { NightSection } from "../details/NightSection";
import { RangePicker } from "../details/RangePicker";
import { dateLabel } from "../lib/format";
import s from "../details/Details.module.css";

const short = (iso: string) => dateLabel(iso, { day: "numeric", month: "short" });

export function DetailsPage() {
  const [params, setParams] = useSearchParams();
  const summary = useSummary(params.get("start") ?? undefined, params.get("end") ?? undefined);
  const d = summary.data;

  const setRange = (start: string, end: string) => {
    const next = new URLSearchParams(params);
    next.set("start", start);
    next.set("end", end);
    setParams(next, { replace: true });
  };

  return (
    <Layout crumb="phone details" footer={d && `data up to ${short(d.data_through.slice(0, 10))}, ${d.data_through.slice(11)}`}>
      <NightSection />
      {!d ? (
        <p className="muted">{summary.error ? `Couldn't load: ${summary.error.message}` : "Loading…"}</p>
      ) : (
        <>
          <Section title="the numbers." aside={<RangePicker data={d} onChange={setRange} />}>
            <p className="muted">{short(d.range[0])} to {short(d.range[1])}, {d.days} full days, compared with the {d.days} days before.</p>
            <Figures d={d} />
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
        </>
      )}
    </Layout>
  );
}
