// The handwritten notes in the margin. Each one comes from a simple rule on
// real data; when no rule applies, no note is drawn. (Boring mode hides them.)

/** Header note when it's actually late: "it's 1am, isn't it? ↑". */
export function lateNightNote(now: Date): string | null {
  const h = now.getHours();
  if (h >= 23 || h < 5) return `it's ${h % 12 || 12}${h < 12 ? "am" : "pm"}, isn't it? ↑`;
  return null;
}
