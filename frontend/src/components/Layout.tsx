// Page frame: header (name, switches), then the page.
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAppearance } from "../lib/appearance";
import { Switch } from "./ui";
import s from "./Layout.module.css";

export function Layout({ children }: { children: ReactNode }) {
  const look = useAppearance();

  return (
    <div className="page">
      <div className={s.sky} aria-hidden="true">
        <span /><span /><span />
      </div>
      <header className={s.top}>
        <div className={s.brand}>
          <Link to="/" className={s.name}>jeryl-os</Link>
          <small>a habit tracker that tells on me</small>
        </div>
        <div className={s.switches}>
          <Switch label="boring mode" on={look.boring} onToggle={look.toggleBoring} />
          <Switch label="lights off" on={look.lights === "off"} onToggle={look.toggleLights} />
        </div>
      </header>

      <main>{children}</main>
    </div>
  );
}
