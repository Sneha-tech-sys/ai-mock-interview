/** Turn an API error into a sentence a user can act on. */
export function errorMessage(err, fallback = "Something went wrong. Please try again.") {
  if (err?.code === "ERR_NETWORK") return "Can't reach the server. Is the backend running?";
  if (err?.code === "ECONNABORTED") return "The request took too long. Please try again.";
  const detail = err?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail.map((d) => String(d.msg || "").replace(/^Value error, /, "")).join(". ");
  }
  return fallback;
}

export function formatDate(iso) {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export function formatDateTime(iso) {
  return new Date(iso).toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function formatDuration(totalSec) {
  const s = Math.max(0, Math.round(totalSec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** Score band used for badges: always shown with a text label, never colour alone. */
export function scoreBand(score) {
  if (score >= 8) return { label: "Strong", className: "bg-emerald-50 text-emerald-800 ring-emerald-600/30" };
  if (score >= 5) return { label: "Fair", className: "bg-amber-50 text-amber-800 ring-amber-600/30" };
  return { label: "Needs work", className: "bg-rose-50 text-rose-800 ring-rose-600/30" };
}

export const DIFFICULTIES = [
  { value: "easy", label: "Easy", hint: "Definitions and core concepts" },
  { value: "medium", label: "Medium", hint: "How and why, trade-offs, scenarios" },
  { value: "hard", label: "Hard", hint: "Internals, edge cases, design" },
];

/** Consecutive days (ending today or yesterday) with at least one attempt. */
export function dayStreak(attempts) {
  const days = new Set(attempts.map((a) => new Date(a.created_at).toDateString()));
  const day = new Date();
  if (!days.has(day.toDateString())) day.setDate(day.getDate() - 1);
  let streak = 0;
  while (days.has(day.toDateString())) {
    streak += 1;
    day.setDate(day.getDate() - 1);
  }
  return streak;
}

export const DIFFICULTY_STYLE = {
  easy: "bg-emerald-50 text-emerald-800",
  medium: "bg-amber-50 text-amber-800",
  hard: "bg-rose-50 text-rose-800",
};
