// The page: intro, progress, this week.
import { useEffect, useState } from "react";
import { useCheckSources } from "../api/hooks";
import { Layout } from "../components/Layout";
import { EditHabits } from "../habits/EditHabits";
import { ProgressSection } from "../progress/ProgressSection";
import { WeekSection } from "../week/WeekSection";
import { Intro } from "./Intro";

export function HomePage() {
  const [editing, setEditing] = useState(() => location.hash === "#edit");
  const { mutate: checkSources } = useCheckSources();

  // Ask GitHub for new pushes once per visit; the page redraws if any came in.
  useEffect(() => checkSources(), [checkSources]);

  return (
    <Layout>
      <Intro onEditHabits={() => setEditing(true)} />
      <ProgressSection />
      <WeekSection />
      <EditHabits open={editing} onOpenChange={setEditing} />
    </Layout>
  );
}
