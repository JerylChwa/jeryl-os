// The "edit habits" panel: rename, retarget, reorder, archive, restore, add.
// Every change saves as it's made. Built on Radix Dialog, which handles focus,
// Escape to close and screen readers.
import * as Dialog from "@radix-ui/react-dialog";
import { useState } from "react";
import { useHabitEdits, useHabits } from "../api/hooks";
import type { Habit } from "../api/types";
import s from "./EditHabits.module.css";

const FREQUENCIES = [7, 6, 5, 4, 3, 2, 1];
const often = (n: number) => (n === 7 ? "every day" : `${n}× a week`);

export function EditHabits({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const habits = useHabits();
  const edits = useHabitEdits();
  const [error, setError] = useState("");

  const live = (habits.data ?? []).filter(h => !h.archived);
  const archived = (habits.data ?? []).filter(h => h.archived);

  // run a change, showing any error from the server under the list
  const save = (p: Promise<unknown>) => {
    setError("");
    p.catch(e => setError(`Not saved: ${e.message}`));
  };

  const move = (h: Habit, by: -1 | 1) => {
    const ids = live.map(x => x.id);
    const i = ids.indexOf(h.id);
    [ids[i], ids[i + by]] = [ids[i + by], ids[i]];
    save(edits.reorder.mutateAsync([...ids, ...archived.map(x => x.id)]));
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className={s.overlay} />
        <Dialog.Content className={s.panel}>
          <Dialog.Title className={s.title}>habits.</Dialog.Title>
          <Dialog.Description className={s.sub}>
            Changes save as you make them. A new target counts from this week; earlier weeks keep theirs.
          </Dialog.Description>

          <ul className={s.list}>
            {live.map((h, i) => (
              <li key={h.id} className={s.row}>
                <span className={s.move}>
                  <button onClick={() => move(h, -1)} disabled={i === 0} aria-label={`Move ${h.label} up`}>▲</button>
                  <button onClick={() => move(h, 1)} disabled={i === live.length - 1} aria-label={`Move ${h.label} down`}>▼</button>
                </span>
                <span>
                  <input
                    className={s.input}
                    defaultValue={h.label}
                    maxLength={40}
                    aria-label="Name"
                    onBlur={e => {
                      const label = e.target.value.trim();
                      if (label && label !== h.label) save(edits.change.mutateAsync({ id: h.id, label }));
                    }}
                    onKeyDown={e => e.key === "Enter" && e.currentTarget.blur()}
                  />
                  {h.source && <span className={s.auto}>Filled in from your {h.source === "github" ? "GitHub pushes" : "phone"}</span>}
                </span>
                <select
                  className={s.input}
                  value={h.per_week}
                  aria-label="How often"
                  onChange={e => save(edits.change.mutateAsync({ id: h.id, per_week: Number(e.target.value) }))}
                >
                  {FREQUENCIES.map(n => <option key={n} value={n}>{often(n)}</option>)}
                </select>
                <button className="link" onClick={() => save(edits.change.mutateAsync({ id: h.id, archived: true }))}>archive</button>
              </li>
            ))}
          </ul>

          <AddHabit onAdd={(label, per_week) => edits.add.mutateAsync({ label, per_week })} onError={setError} />

          {archived.length > 0 && (
            <>
              <h3 className={s.h3}>Archived</h3>
              {archived.map(h => (
                <div key={h.id} className={s.archived}>
                  <span>{h.label}</span>
                  <button className="link" onClick={() => save(edits.change.mutateAsync({ id: h.id, archived: false }))}>restore</button>
                </div>
              ))}
            </>
          )}

          <div className={s.actions}>
            <span className={s.error} role="status">{error}</span>
            <Dialog.Close className={s.done}>Done</Dialog.Close>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function AddHabit({ onAdd, onError }: {
  onAdd: (label: string, perWeek: number) => Promise<unknown>;
  onError: (msg: string) => void;
}) {
  const [label, setLabel] = useState("");
  const [perWeek, setPerWeek] = useState(7);

  const submit = (e: React.SubmitEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!label.trim()) return;
    onError("");
    onAdd(label.trim(), perWeek)
      .then(() => setLabel(""))
      .catch(err => onError(`Not saved: ${err.message}`));
  };

  return (
    <>
      <h3 className={s.h3}>Add a habit</h3>
      <form className={s.add} onSubmit={submit}>
        <input className={s.input} value={label} onChange={e => setLabel(e.target.value)}
               placeholder="e.g. Stretch" maxLength={40} required aria-label="New habit name" />
        <select className={s.input} value={perWeek} onChange={e => setPerWeek(Number(e.target.value))} aria-label="How often">
          {FREQUENCIES.map(n => <option key={n} value={n}>{often(n)}</option>)}
        </select>
        <button className={s.done} type="submit">Add habit</button>
      </form>
    </>
  );
}
