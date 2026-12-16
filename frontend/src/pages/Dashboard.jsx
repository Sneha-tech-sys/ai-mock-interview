import { lazy, Suspense, useCallback, useEffect, useState } from "react";
import { Link } from "react-router";
import { getCategories, getHistory } from "../api/endpoints";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import ReviewPlanCard from "../components/ReviewPlanCard";
import ScoreBadge from "../components/ScoreBadge";
import { useAuth } from "../context/AuthContext";
import { dayStreak, errorMessage, formatDateTime } from "../utils/format";

// The charting library is large; load it after the rest of the dashboard.
const ScoreTrendChart = lazy(() => import("../components/ScoreTrendChart"));

const CATEGORY_ICONS = {
  languages: "{ }",
  "cs-fundamentals": "⚙",
  "system-design": "◫",
  frontend: "</>",
  backend: "λ",
  databases: "⛁",
  devops: "∞",
  hr: "☺",
};

function StatTile({ label, value, hint }) {
  return (
    <div className="card">
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl text-slate-900">{value}</p>
      {hint && <p className="mt-1 text-[11px] leading-snug text-slate-500 sm:text-xs">{hint}</p>}
    </div>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const [categories, setCategories] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [cats, history] = await Promise.all([getCategories(), getHistory({ limit: 100 })]);
      setCategories(cats);
      setAttempts(history);
    } catch (err) {
      setError(errorMessage(err, "Couldn't load your dashboard."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    // Initial fetch; the same loader backs the "Try again" button.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load();
  }, [load]);

  if (loading) return <LoadIndicator />;

  const scored = attempts.filter((a) => a.score !== null);
  const average = scored.length ? (scored.reduce((s, a) => s + a.score, 0) / scored.length).toFixed(1) : "—";
  const streak = dayStreak(attempts);
  const firstName = (user.full_name || "").split(" ")[0];

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-xl font-semibold sm:text-2xl text-slate-900">{firstName ? `Hi ${firstName}` : "Welcome"} 👋</h1>
        <p className="mt-1 text-sm text-slate-600">Start a mock interview on your stack, from your resume, or pick a category.</p>
      </div>

      <div className="stagger grid gap-3 sm:grid-cols-2 sm:gap-4">
        <Link to="/stack" className="card card-link group relative overflow-hidden hover:border-indigo-300">
          <span aria-hidden="true" className="absolute -top-10 -right-10 h-32 w-32 rounded-full bg-linear-to-br from-accent-from/30 to-accent-to/20 blur-2xl" />
          <p className="text-xs font-semibold tracking-wide text-indigo-700 uppercase">Mock interview</p>
          <p className="mt-1 text-lg font-semibold text-slate-900">My stack →</p>
          <p className="mt-1 text-sm text-slate-600">Pick React, Node.js, PostgreSQL, Docker… and get a mixed interview for your role.</p>
        </Link>
        <Link to="/resume" className="card card-link group relative overflow-hidden hover:border-indigo-300">
          <span aria-hidden="true" className="absolute -top-10 -right-10 h-32 w-32 rounded-full bg-linear-to-br from-accent-to/30 to-accent-from/20 blur-2xl" />
          <p className="text-xs font-semibold tracking-wide text-indigo-700 uppercase">Personal</p>
          <p className="mt-1 text-lg font-semibold text-slate-900">From my resume →</p>
          <p className="mt-1 text-sm text-slate-600">Upload your resume and get asked about your own projects and experience.</p>
        </Link>
        <Link to="/job" className="card card-link group relative overflow-hidden hover:border-indigo-300 sm:col-span-2">
          <p className="text-xs font-semibold tracking-wide text-indigo-700 uppercase">Applying somewhere?</p>
          <p className="mt-1 text-lg font-semibold text-slate-900">Match a job description →</p>
          <p className="mt-1 text-sm text-slate-600">
            Paste a posting: see your skill gaps against your resume and practise an interview built for that role.
          </p>
        </Link>
      </div>

      <ReviewPlanCard />

      <ErrorMessage onRetry={load}>{error}</ErrorMessage>

      <section aria-labelledby="categories-heading">
        <h2 id="categories-heading" className="sr-only">Categories</h2>
        <div className="stagger grid gap-3 sm:grid-cols-2 sm:gap-4">
          {categories.map((c) => (
            <Link key={c.id} to={`/category/${c.slug}`} className="card card-link group flex items-start gap-3 hover:border-indigo-300 hover:shadow-md sm:gap-4">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-indigo-50 font-mono text-sm font-bold text-indigo-700">
                {CATEGORY_ICONS[c.slug] || "?"}
              </span>
              <span>
                <span className="block font-semibold text-slate-900 group-hover:text-indigo-700">{c.name}</span>
                <span className="mt-0.5 block text-sm text-slate-600">{c.description}</span>
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section aria-labelledby="progress-heading" className="space-y-4">
        <h2 id="progress-heading" className="text-lg font-semibold text-slate-900">Your progress</h2>
        <div className="stagger grid grid-cols-3 gap-2 sm:gap-4">
          <StatTile label="Answers" value={attempts.length} hint={attempts.length >= 100 ? "showing the latest 100" : null} />
          <StatTile label="Average score" value={average} hint={scored.length ? "out of 10" : "no answers yet"} />
          <StatTile label="Day streak" value={streak} hint={streak ? "keep it going" : "practise today to start one"} />
        </div>
        <div className="card">
          <h3 className="mb-3 text-sm font-semibold text-slate-900">Score trend</h3>
          <Suspense fallback={<div className="h-64" />}>
            <ScoreTrendChart attempts={attempts} />
          </Suspense>
        </div>
      </section>

      {attempts.length > 0 && (
        <section aria-labelledby="recent-heading" className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 id="recent-heading" className="text-lg font-semibold text-slate-900">Recent answers</h2>
            <Link to="/history" className="text-sm font-medium text-indigo-700 hover:underline">
              See all
            </Link>
          </div>
          <ul className="card stagger divide-y divide-slate-100 p-0 sm:p-0">
            {attempts.slice(0, 5).map((a) => (
              <li key={a.id}>
                <Link to={`/attempt/${a.id}`} className="flex items-center justify-between gap-3 px-4 py-3 transition-colors hover:bg-slate-50 sm:gap-4 sm:px-5">
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium text-slate-900">{a.question_text}</span>
                    <span className="text-xs text-slate-500">
                      {a.topic} · {a.difficulty} · {formatDateTime(a.created_at)}
                    </span>
                  </span>
                  <ScoreBadge score={a.score} />
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
