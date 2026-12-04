// Data hooks. TanStack Query caches each response by its key; after a change
// (a tick, an edited habit, a refresh) we invalidate the keys it affects and
// the matching parts of the page reload on their own.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type { CheckResult, Habit, History, ISODate, Night, Summary, Week } from "./types";

export const keys = {
  week: (start?: ISODate) => ["week", start ?? "current"] as const,
  history: (days: number) => ["history", days] as const,
  habits: ["habits"] as const,
  summary: (start?: ISODate, end?: ISODate) => ["summary", start ?? "", end ?? ""] as const,
  night: ["night"] as const,
};

// Everything that shows habit results, for invalidating after a change.
const HABIT_DATA = [["week"], ["history"], ["habits"]];

export function useWeek(start?: ISODate) {
  return useQuery({
    queryKey: keys.week(start),
    queryFn: () => api<Week>("GET", "/api/week" + (start ? `?start=${start}` : "")),
  });
}

export function useHistory(days: number) {
  return useQuery({
    queryKey: keys.history(days),
    queryFn: () => api<History>("GET", `/api/history?days=${days}`),
  });
}

export function useHabits() {
  return useQuery({ queryKey: keys.habits, queryFn: () => api<Habit[]>("GET", "/api/habits") });
}

export function useSummary(start?: ISODate, end?: ISODate) {
  const q = new URLSearchParams();
  if (start) q.set("start", start);
  if (end) q.set("end", end);
  return useQuery({
    queryKey: keys.summary(start, end),
    queryFn: () => api<Summary>("GET", "/api/summary?" + q),
  });
}

/** Last night (noon to noon). null when there's no phone data yet. */
export function useNight() {
  return useQuery({ queryKey: keys.night, queryFn: () => api<Night | null>("GET", "/api/night") });
}

function useInvalidate() {
  const client = useQueryClient();
  return (queryKeys: readonly (readonly unknown[])[]) =>
    Promise.all(queryKeys.map(queryKey => client.invalidateQueries({ queryKey })));
}

export function useSetTick() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (t: { date: ISODate; habit: string; done: boolean }) =>
      api("PUT", `/api/habits/${t.date}/${t.habit}`, { done: t.done }),
    onSettled: () => invalidate(HABIT_DATA),
  });
}

export function useHabitEdits() {
  const invalidate = useInvalidate();
  const after = { onSuccess: () => invalidate(HABIT_DATA) };
  return {
    add: useMutation({ mutationFn: (h: { label: string; per_week: number }) => api("POST", "/api/habits", h), ...after }),
    change: useMutation({
      mutationFn: ({ id, ...c }: { id: string; label?: string; per_week?: number; archived?: boolean }) =>
        api("PATCH", `/api/habits/${id}`, c),
      ...after,
    }),
    reorder: useMutation({ mutationFn: (ids: string[]) => api("POST", "/api/habits/order", { ids }), ...after }),
  };
}

// Ask GitHub for new pushes (the server skips it when there's nothing to gain).
export function useCheckSources() {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: () => api<CheckResult>("POST", "/api/sources/check"),
    onSuccess: r => (r.github.new || r.github.error ? invalidate(HABIT_DATA) : undefined),
  });
}

// Copy new phone data, parse it and check GitHub; then reload everything.
export function useRefresh() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: () => api("POST", "/api/refresh"),
    onSettled: () => client.invalidateQueries(),
  });
}
