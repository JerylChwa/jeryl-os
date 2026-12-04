import { describe, expect, it } from "vitest";
import type { HistoryDay, HistoryItem } from "../api/types";
import { bestWeek, dotState, level, toWeeks } from "./progress";

const item = (id: string, v: boolean | null, daily = true): HistoryItem => ({
  id, v, daily, source: null, notes: null, self_reported: false, week_done: 0, week_target: daily ? 7 : 4,
});
const day = (items: HistoryItem[], date = "2026-12-01"): HistoryDay => ({ date, future: false, items });

describe("level", () => {
  it("is null when nothing was expected", () => {
    expect(level(day([]))).toBeNull();
    expect(level(day([item("gym", false, false)]))).toBeNull();     // weekly habit not done: not expected
    expect(level(day([item("slept", null)]))).toBeNull();          // no data
  });

  it("is full green only when every expected habit was done", () => {
    expect(level(day([item("read", true), item("code", true)]))).toBe(4);
    expect(level(day([item("read", true), item("code", true), item("gym", true, false)]))).toBe(4);
    // 4 of 5 used to round up to full green; it must not
    expect(level(day([item("a", true), item("b", true), item("c", true), item("d", true), item("e", false)]))).toBe(3);
  });

  it("doesn't count a weekly habit against a day it wasn't done", () => {
    expect(level(day([item("read", true), item("gym", false, false)]))).toBe(4);
  });

  it("is 0 when expected habits were all missed", () => {
    expect(level(day([item("read", false), item("code", false)]))).toBe(0);
  });
});

describe("dotState", () => {
  it("rings a missed daily habit and fades the rest", () => {
    expect(dotState(item("read", true))).toBe("done");
    expect(dotState(item("read", false))).toBe("missed");
    expect(dotState(item("gym", false, false))).toBe("rest");
    expect(dotState(item("slept", null))).toBe("rest");
  });
});

describe("toWeeks", () => {
  it("pads the first week so columns line up with Monday", () => {
    const days = ["2026-12-03", "2026-12-04"].map(date => ({ date }));
    const weeks = toWeeks(days, () => 3);                           // Thursday
    expect(weeks[0]).toEqual([null, null, null, { date: "2026-12-03" }, { date: "2026-12-04" }]);
  });
});

describe("bestWeek", () => {
  const full = day([item("read", true)]);
  const none = day([item("read", false)]);
  it("picks the single best week", () => {
    expect(bestWeek([[none, none], [full, full, full], [full, none]])).toBe(1);
  });
  it("stays quiet on ties or weak weeks", () => {
    expect(bestWeek([[full, full], [full, full]])).toBeNull();
    expect(bestWeek([[full], [none]])).toBeNull();
  });
});
