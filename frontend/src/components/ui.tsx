// Small building blocks used across the pages.
import type { CSSProperties, ReactNode } from "react";
import s from "./ui.module.css";

/** A section: an optional lowercase italic serif title ("progress.") and an optional right-hand slot. */
export function Section({ title, aside, children }: { title?: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className={s.section}>
      <div className={s.head}>
        {title && <h2 className={s.title}>{title}</h2>}
        {aside}
      </div>
      {children}
    </section>
  );
}

/** A handwritten note in the margin. Hidden in boring mode. Position it with `style`. */
export function PenNote({ children, style }: { children: ReactNode; style?: CSSProperties }) {
  return (
    <span className={s.pen} style={style} aria-hidden="true">
      {children}
    </span>
  );
}

/** An on/off switch with its label on the left. */
export function Switch({ label, on, onToggle }: { label: string; on: boolean; onToggle: () => void }) {
  return (
    <button className={s.switch} aria-pressed={on} onClick={onToggle}>
      {label} <i />
    </button>
  );
}

/** A pill-shaped choice between a few options. */
export function Segmented<T extends string>({ options, value, onChange }: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div className={s.seg} role="group">
      {options.map(o => (
        <button key={o.value} aria-pressed={o.value === value} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** A thin progress track. `value` is 0-1. */
export function Bar({ value, tone = "leaf" }: { value: number; tone?: "leaf" | "pencil" }) {
  return (
    <div className={s.bar}>
      <i style={{ width: `${Math.round(Math.min(1, Math.max(0, value)) * 100)}%` }} className={s[tone]} />
    </div>
  );
}
