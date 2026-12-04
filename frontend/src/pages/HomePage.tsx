// The main page: intro, progress, this week, last night.
import { useEffect, useState } from "react";
import { useCheckSources, useWeek } from "../api/hooks";
import { Layout } from "../components/Layout";
import { LastNight } from "../night/LastNight";
import { ProgressSection } from "../progress/ProgressSection";
import { WeekSection } from "../week/WeekSection";
import { dateLabel } from "../lib/format";
import { Intro } from "./Intro";

export function HomePage() {
  const [, setEditing] = useState(false);       // the edit-habits dialog comes next
  const { mutate: checkSources } = useCheckSources();
  const through = useWeek().data?.data_through;

  // Ask GitHub for new pushes once per visit; the page redraws if any came in.
  useEffect(() => checkSources(), [checkSources]);

  return (
    <Layout footer={through ? `last parsed ${dateLabel(through.slice(0, 10), { day: "numeric", month: "short" })}, ${through.slice(11)}` : null}>
      <Intro onEditHabits={() => setEditing(true)} />
      <ProgressSection />
      <WeekSection />
      <LastNight />
    </Layout>
  );
}
