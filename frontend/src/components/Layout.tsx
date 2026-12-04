// Page frame: header (name, switches), the page, and the footer.
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAppearance } from "../lib/appearance";
import { lateNightNote } from "../lib/penNotes";
import { PenNote, Switch } from "./ui";
import s from "./Layout.module.css";

export function Layout({ crumb, children, footer }: { crumb?: string; children: ReactNode; footer?: ReactNode }) {
  const look = useAppearance();
  const late = lateNightNote(new Date());

  return (
    <div className="page">
      <header className={s.top}>
        <div className={s.brand}>
          <Link to="/" className={s.name}>jeryl-os</Link>
          {crumb ? <span className={s.crumb}>/ {crumb}</span> : null}
          <small>a habit tracker that tells on me</small>
        </div>
        <div className={s.switches}>
          <Switch label="boring mode" on={look.boring} onToggle={look.toggleBoring} />
          <Switch label="lights off" on={look.lights === "off"} onToggle={look.toggleLights} />
          {late && <PenNote style={{ right: -8, top: 34, transform: "rotate(-3deg)" }}>{late}</PenNote>}
        </div>
      </header>

      <main>{children}</main>

      <footer className={s.foot}>
        <span>{footer}</span>
        <span>psst: press L</span>
      </footer>
    </div>
  );
}
