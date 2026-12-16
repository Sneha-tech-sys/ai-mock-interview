import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { getCategories, startMock } from "../api/endpoints";
import ProctorToggle from "../proctoring/ProctorToggle";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import { DIFFICULTIES, errorMessage } from "../utils/format";

const STORAGE_KEY = "my-stack";
const keyOf = (p) => `${p.category}::${p.topic}`;

function loadSaved() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) ?? [];
  } catch {
    return [];
  }
}

/** Pick your technologies, then take a mock interview that rotates through them. */
export default function Stack() {
  const navigate = useNavigate();
  const location = useLocation();
  const [categories, setCategories] = useState([]);
  const [picked, setPicked] = useState(() => {
    const preset = location.state?.preset;
    return new Set((preset?.length ? preset : loadSaved()).map(keyOf));
  });
  const [difficulty, setDifficulty] = useState("medium");
  const [numQuestions, setNumQuestions] = useState(5);
  const [proctored, setProctored] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getCategories()
      .then((cats) => setCategories(cats.filter((c) => c.slug !== "hr" && c.topics?.length)))
      .catch((err) => setError(errorMessage(err)));
  }, []);

  const selection = useMemo(
    () =>
      categories.flatMap((c) => c.topics.filter((t) => picked.has(`${c.slug}::${t}`)).map((t) => ({ category: c.slug, topic: t }))),
    [categories, picked],
  );

  useEffect(() => {
    if (categories.length) localStorage.setItem(STORAGE_KEY, JSON.stringify(selection));
  }, [categories.length, selection]);

  function toggle(key) {
    setPicked((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  async function start() {
    setStarting(true);
    setError("");
    try {
      const first = await startMock({ mode: "stack", stack: selection.slice(0, 20), difficulty, num_questions: numQuestions, proctored });
      navigate(`/mock/${first.session_id}`, { state: { first } });
    } catch (err) {
      setError(errorMessage(err, "Couldn't start the interview."));
      setStarting(false);
    }
  }

  if (starting) return <LoadIndicator message="Setting up your stack interview…" fullPage />;
  if (!categories.length && !error) return <LoadIndicator />;

  return (
    <div className="mx-auto max-w-3xl space-y-6 pb-36 md:pb-0">
      <div>
        <h1 className="text-xl font-semibold sm:text-2xl text-slate-900">My stack</h1>
        <p className="mt-1 text-sm text-slate-600">
          Pick the technologies you work with. Your mock interview will rotate through them, like a real interview for your role.
        </p>
      </div>

      {categories.map((c) => (
        <section key={c.slug} className="card space-y-3">
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-base font-semibold text-slate-900">{c.name}</h2>
            <button
              type="button"
              className="text-xs font-medium text-indigo-700 hover:underline"
              onClick={() => {
                const all = c.topics.every((t) => picked.has(`${c.slug}::${t}`));
                setPicked((prev) => {
                  const next = new Set(prev);
                  c.topics.forEach((t) => (all ? next.delete(`${c.slug}::${t}`) : next.add(`${c.slug}::${t}`)));
                  return next;
                });
              }}
            >
              {c.topics.every((t) => picked.has(`${c.slug}::${t}`)) ? "Clear" : "Select all"}
            </button>
          </div>
          <div className="flex flex-wrap gap-2">
            {c.topics.map((t) => {
              const key = `${c.slug}::${t}`;
              const on = picked.has(key);
              return (
                <button
                  key={key}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(key)}
                  className={`rounded-full px-3.5 py-1.5 text-sm font-medium ring-1 ring-inset transition active:scale-95 ${
                    on ? "bg-indigo-600 text-on-accent ring-indigo-600" : "bg-surface text-slate-700 ring-slate-300 hover:bg-slate-50"
                  }`}
                >
                  {on && "✓ "}
                  {t}
                </button>
              );
            })}
          </div>
        </section>
      ))}

      <ErrorMessage>{error}</ErrorMessage>

      {/* Sticky on phones, above the bottom tab bar. */}
      <div className="card fixed inset-x-3 bottom-[calc(4.75rem+env(safe-area-inset-bottom))] z-10 space-y-3 shadow-lg md:static md:inset-auto md:shadow-card">
        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-lg bg-slate-100 p-1">
            {DIFFICULTIES.map((d) => (
              <button
                key={d.value}
                type="button"
                aria-pressed={difficulty === d.value}
                onClick={() => setDifficulty(d.value)}
                className={`rounded-md px-3 py-1 text-sm font-medium ${difficulty === d.value ? "bg-surface text-slate-900 shadow-sm" : "text-slate-600"}`}
              >
                {d.label}
              </button>
            ))}
          </div>
          <select aria-label="Number of questions" className="input w-auto" value={numQuestions} onChange={(e) => setNumQuestions(Number(e.target.value))}>
            {[3, 5, 7, 10].map((n) => (
              <option key={n} value={n}>{n} questions</option>
            ))}
          </select>
          <span className="text-sm text-slate-500">{selection.length} selected</span>
        </div>
        <ProctorToggle checked={proctored} onChange={setProctored} />
        <button type="button" className="btn-primary w-full py-2.5" disabled={!selection.length} onClick={start}>
          Start mock interview on my stack
        </button>
      </div>
    </div>
  );
}
