// Shapes of the JSON that server.py returns. Written by hand from the API
// (its responses aren't declared as pydantic models, so /openapi.json has no
// response schemas to generate these from). Dates are "YYYY-MM-DD" strings.

export type ISODate = string;

// ---- GET /api/week ----
export interface WeekDay {
  date: ISODate;
  future: boolean;
  has_data: boolean;
  partial: boolean;
  doom_min: number | null;
  doom_late_min: number | null;
  total_min: number | null;
  put_down: string | null;          // "1:12" local time the phone went down, or null
  slept_early: boolean | null;
}

export type HabitSource = "phone" | "github" | null;

export interface WeekHabit {
  id: string;
  label: string;
  kind: "manual" | "auto";
  source: HabitSource;
  per_week: number;                 // 1-7, 7 = every day
  target: number;                   // this week's target (smaller if added mid-week)
  done: number;
  hit: boolean;
  created: ISODate;
  days: Record<ISODate, boolean | null>;   // null: no data / before the habit existed
  notes: Record<ISODate, string[]>;        // e.g. GitHub "owner/repo (branch)"
  self_reported: ISODate[];
}

export interface SourceStatus {
  configured: boolean;
  checked_at: number | null;
  error: string | null;
}

export interface Week {
  start: ISODate;
  today: ISODate;
  data_through: string | null;      // "YYYY-MM-DD HH:MM"
  slept_early_by: string;           // "00:00"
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
  kind: "manual" | "auto";
  source: HabitSource;
  position: number;
  created: ISODate;
  archived: ISODate | null;
  per_week: number;
}

// ---- GET /api/summary ----
// Night times are minutes after 12:00 noon (so 720 = midnight).
export interface NightBlock { s: number; e: number; app: string }
export interface Night {
  date: ISODate;
  complete: boolean;
  data_end: number;
  has_data: boolean;
  blocks: NightBlock[];
  late_min: number;
  doom_late_min: number;
  put_down: { m: number; t: string } | null;
  picked_up: { m: number; t: string } | null;
  longest: { s: string; e: string; min: number; app: string } | null;
}

export interface DailyTotal {
  date: ISODate;
  total: number;
  late: number;
  pickups: number;
  partial: boolean;
  cats: Record<string, number>;
}

export interface Summary {
  generated: string;
  data_through: string;
  available: [ISODate, ISODate];
  last_full: ISODate;
  range: [ISODate, ISODate];
  days: number;
  daily: DailyTotal[];
  avg: number | null; avg_prev: number | null;
  doom: number | null; doom_prev: number | null;
  late: number | null; late_prev: number | null;
  pickups: number | null; pickups_prev: number | null;
  apps: { name: string; cat: string; min: number }[];
  heatmap: number[][];              // [weekday Mon..Sun][hour 0..23] average minutes
  monthly: { month: string; days: number; avg_total: number; avg_late: number; avg_pickups: number; top_app: string }[];
  night: Night | null;
}

// ---- POST /api/sources/check ----
export type CheckResult = { github: { new?: number; error?: string; skipped?: boolean; busy?: boolean } };
