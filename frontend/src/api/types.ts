// Shapes of the JSON that server.py returns. Written by hand from the API
// (its responses aren't declared as pydantic models, so /openapi.json has no
// response schemas to generate these from). Dates are "YYYY-MM-DD" strings.

export type ISODate = string;

// ---- GET /api/week ----
export interface WeekDay {
  date: ISODate;
  future: boolean;
}

export type HabitSource = "github" | null;

export interface WeekHabit {
  id: string;
  label: string;
  source: HabitSource;              // null: ticked by hand
  per_week: number;                 // 1-7, 7 = every day
  target: number;                   // this week's target (smaller if added mid-week)
  done: number;
  hit: boolean;
  created: ISODate;
  days: Record<ISODate, boolean | null>;   // null: not known yet / before the habit existed
  notes: Record<ISODate, string[]>;        // e.g. GitHub "owner/repo (branch)"
  self_reported: ISODate[];
}

export interface SourceStatus {
  configured: boolean;
  error: string | null;
}

export interface Week {
  start: ISODate;
  today: ISODate;
  days: WeekDay[];
  habits: WeekHabit[];
  sources: { github: SourceStatus };
}

// ---- GET /api/history ----
export interface HistoryItem {
  id: string;
  v: boolean | null;
  daily: boolean;
  source: HabitSource;
  notes: string[] | null;
  self_reported: boolean;
  week_done: number;
  week_target: number;
}

export interface HistoryDay {
  date: ISODate;
  future: boolean;
  items: HistoryItem[];
}

export interface HabitRate {
  id: string;
  label: string;
  per_week: number;
  hit: number;
  of: number;
  unit: "days" | "weeks";
}

export interface History {
  start: ISODate;
  end: ISODate;
  today: ISODate;
  days: HistoryDay[];
  habits: HabitRate[];
}

// ---- GET /api/habits ----
export interface Habit {
  id: string;
  label: string;
  source: HabitSource;
  created: ISODate;
  archived: ISODate | null;
  per_week: number;
}

// ---- POST /api/sources/check ----
export type CheckResult = { github: { new?: number; error?: string; skipped?: boolean; busy?: boolean } };
