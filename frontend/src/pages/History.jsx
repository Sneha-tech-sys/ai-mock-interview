import { useCallback, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { getCategories, getHistory } from "../api/endpoints";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import ScoreBadge from "../components/ScoreBadge";
import { DIFFICULTIES, errorMessage, formatDate, formatDateTime } from "../utils/format";

const PAGE = 20;

function groupByDay(attempts) {
  const groups = [];
  for (const a of attempts) {
    const day = formatDate(a.created_at);
    if (groups.at(-1)?.day !== day) groups.push({ day, items: [] });
    groups.at(-1).items.push(a);
  }
  return groups;
}

export default function History() {
  const [params, setParams] = useSearchParams();
  const category = params.get("category") || "";
  const difficulty = params.get("difficulty") || "";

  const [categories, setCategories] = useState([]);
  const [attempts, setAttempts] = useState([]);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getCategories().then(setCategories).catch(() => {});
  }, []);

  const fetchPage = useCallback(
    (offset) =>
      getHistory({ limit: PAGE, offset, category: category || undefined, difficulty: difficulty || undefined }),
    [category, difficulty],
  );

  const loadFirst = useCallback(() => {
    setLoading(true);
    setError("");
    fetchPage(0)
      .then((rows) => {
        setAttempts(rows);
        setHasMore(rows.length === PAGE);
      })
      .catch((err) => setError(errorMessage(err, "Couldn't load your history.")))
      .finally(() => setLoading(false));
  }, [fetchPage]);

  useEffect(() => {
    // Initial fetch; the same loader backs the "Try again" button.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadFirst();
  }, [loadFirst]);

  async function loadMore() {
    setLoadingMore(true);
    try {
      const rows = await fetchPage(attempts.length);
      setAttempts((prev) => [...prev, ...rows]);
      setHasMore(rows.length === PAGE);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoadingMore(false);
    }
  }

  function setFilter(key, value) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold sm:text-2xl text-slate-900">History</h1>

      <div className="flex flex-wrap gap-3">
        <label className="sr-only" htmlFor="f-category">Category</label>
        <select id="f-category" className="input w-auto" value={category} onChange={(e) => setFilter("category", e.target.value)}>
          <option value="">All categories</option>
          {categories.map((c) => (
            <option key={c.slug} value={c.slug}>{c.name}</option>
          ))}
        </select>
        <label className="sr-only" htmlFor="f-difficulty">Difficulty</label>
        <select id="f-difficulty" className="input w-auto" value={difficulty} onChange={(e) => setFilter("difficulty", e.target.value)}>
          <option value="">All difficulties</option>
          {DIFFICULTIES.map((d) => (
            <option key={d.value} value={d.value}>{d.label}</option>
          ))}
        </select>
      </div>

      <ErrorMessage onRetry={loadFirst}>{error}</ErrorMessage>

      {loading ? (
        <LoadIndicator />
      ) : attempts.length === 0 ? (
        <div className="card text-center">
          <p className="text-sm text-slate-600">{category || difficulty ? "No answers match these filters." : "You haven't answered any questions yet."}</p>
          <Link to="/dashboard" className="btn-primary mt-4">Start practising</Link>
        </div>
      ) : (
        <div className="space-y-6">
          {groupByDay(attempts).map((group) => (
            <section key={group.day}>
              <h2 className="mb-2 text-xs font-semibold tracking-wide text-slate-500 uppercase">{group.day}</h2>
              <ul className="card stagger divide-y divide-slate-100 p-0 sm:p-0">
                {group.items.map((a) => (
                  <li key={a.id}>
                    <Link to={`/attempt/${a.id}`} className="flex items-center justify-between gap-4 px-5 py-3 hover:bg-slate-50">
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium text-slate-900">{a.question_text}</span>
                        <span className="text-xs text-slate-500">
                          {a.topic} · {a.difficulty} · {a.answer_mode === "audio" ? "spoken" : "typed"} · {formatDateTime(a.created_at)}
                        </span>
                      </span>
                      <ScoreBadge score={a.score} />
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}
          {hasMore && (
            <div className="text-center">
              <button type="button" className="btn-secondary" onClick={loadMore} disabled={loadingMore}>
                {loadingMore ? "Loading…" : "Load more"}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
