// Page frame: header (name, switches), then the page.
import { useEffect, useRef, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAppearance } from "../lib/appearance";
import { Switch } from "./ui";
import s from "./Layout.module.css";

export function Layout({ children }: { children: ReactNode }) {
  const look = useAppearance();
  const sky = useRef<HTMLDivElement>(null);

  // Let the backdrop follow the cursor: a glow tracks it, the washes drift the
  // other way for depth. We only publish the pointer position as two CSS vars
  // (0–1); all the movement itself lives in CSS. Skipped when motion is off.
  useEffect(() => {
    const el = sky.current;
    if (!el || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0;
    const onMove = (e: PointerEvent) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        el.style.setProperty("--mx", (e.clientX / window.innerWidth).toFixed(4));
        el.style.setProperty("--my", (e.clientY / window.innerHeight).toFixed(4));
      });
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    return () => {
      window.removeEventListener("pointermove", onMove);
      cancelAnimationFrame(raf);
    };
  }, []);

  return (
    <div className="page">
      <div className={s.sky} ref={sky} aria-hidden="true">
        <span /><span /><span />
        <i className={s.glow} />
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
