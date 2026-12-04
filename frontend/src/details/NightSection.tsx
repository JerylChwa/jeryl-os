// "last night." on the details page: the 24-hour dial and what it says.
import { useNight } from "../api/hooks";
import { Section } from "../components/ui";
import { clock12, dateLabel, minutes } from "../lib/format";
import { NightDial } from "./NightDial";
import s from "./Details.module.css";

export function NightSection() {
  const night = useNight().data;
  if (!night) return null;
  const { put_down, picked_up, longest } = night;

  return (
    <Section title="last night.">
      <div className={s.night}>
        <NightDial night={night} />
        <div>
          <p className="muted">{dateLabel(night.date, { weekday: "long", day: "numeric", month: "long" })} night</p>
          <p className={s.headline}>{put_down ? <>Phone down at {clock12(put_down.t)}.</> : "No real break overnight."}</p>
          <p>{minutes(night.late_min) || "0m"} on the phone after 11pm.</p>
          {longest && longest.min >= 15 && <p>Longest stretch: {longest.s} to {longest.e}, mostly {longest.app}.</p>}
          {picked_up && <p>Picked up again at {clock12(picked_up.t)}.</p>}
          {!night.complete && <p className="muted">Data for this night isn't complete yet.</p>}
        </div>
      </div>
    </Section>
  );
}
