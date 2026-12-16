import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { analyzeJob, startMock } from "../api/endpoints";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import ProctorToggle from "../proctoring/ProctorToggle";
import { DIFFICULTIES, errorMessage } from "../utils/format";

const MIN_CHARS = 150;
const MAX_CHARS = 15000;

function Chips({ items, tone }) {
  const styles = {
    good: "bg-emerald-50 text-emerald-800",
    bad: "bg-rose-50 text-rose-800",
    warn: "bg-amber-50 text-amber-900",
  };
  return (
    <ul className="flex flex-wrap gap-2">
      {items.map((s) => (
        <li key={s} className={`chip ${styles[tone]}`}>{s}</li>
      ))}
    </ul>
  );
}

function MatchRing({ percent }) {
  const r = 34;
  const c = 2 * Math.PI * r;
  const color = percent >= 75 ? "text-emerald-500" : percent >= 50 ? "text-amber-500" : "text-rose-500";
  return (
    <div className="relative h-24 w-24 shrink-0" role="img" aria-label={`${percent}% match`}>
      <svg viewBox="0 0 80 80" className="h-full w-full -rotate-90">
        <circle cx="40" cy="40" r={r} fill="none" strokeWidth="8" className="stroke-slate-100" />
        <circle
          cx="40" cy="40" r={r} fill="none" strokeWidth="8" strokeLinecap="round"
          className={`${color} stroke-current`} strokeDasharray={c} strokeDashoffset={c * (1 - percent / 100)}
        />
      </svg>
      <span className="absolute inset-0 grid place-items-center text-xl font-semibold text-slate-900 tabular-nums">{percent}%</span>
    </div>
  );
}

export default function JobMatch() {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [difficulty, setDifficulty] = useState("medium");
  const [numQuestions, setNumQuestions] = useState(7);
  const [proctored, setProctored] = useState(false);
  const [starting, setStarting] = useState(false);

  async function analyze(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const r = await analyzeJob(text.trim());
      setResult(r);
      setDifficulty(r.suggested_difficulty);
    } catch (err) {
      setError(errorMessage(err, "Couldn't read this job description. Please try again."));
    } finally {
      setLoading(false);
    }
  }

  async function startInterview() {
    setStarting(true);
    setError("");
    try {
      const first = await startMock({
        mode: "stack", stack: result.interview_plan, difficulty, num_questions: numQuestions, proctored,
      });
      navigate(`/mock/${first.session_id}`, { state: { first } });
    } catch (err) {
      setError(errorMessage(err, "Couldn't start the interview. Please try again."));
      setStarting(false);
    }
  }

  if (starting) return <LoadIndicator message="Setting up your interview for this job…" fullPage />;
  if (loading) return <LoadIndicator message="Reading the job description…" detail="Finding the required skills and comparing them with your resume." fullPage />;

  const p = result?.profile;
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <p className="text-xs font-semibold tracking-wide text-indigo-700 uppercase">Job match</p>
        <h1 className="text-xl font-semibold text-slate-900 sm:text-2xl">Prepare for a specific job</h1>
        <p className="mt-1 text-sm text-slate-600">
          Paste a job posting. See which required skills your resume covers, what's missing, and practise
          an interview built for that role, starting with your gaps.
        </p>
      </div>

      <form onSubmit={analyze} className="card space-y-3">
        <label htmlFor="jd" className="label">Job description</label>
        <textarea
          id="jd"
          rows={result ? 4 : 10}
          maxLength={MAX_CHARS}
          className="input resize-y text-sm leading-relaxed"
          placeholder="Paste the full posting: title, requirements, responsibilities…"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs text-slate-500 tabular-nums">
            {text.trim().length < MIN_CHARS ? `${MIN_CHARS - text.trim().length} more characters needed` : `${text.length}/${MAX_CHARS}`}
          </span>
          <button type="submit" className="btn-primary" disabled={text.trim().length < MIN_CHARS}>
            {result ? "Analyse again" : "Analyse job"}
          </button>
        </div>
        <p className="text-xs text-slate-500">The posting isn't saved. Only the analysis is shown to you.</p>
      </form>

      <ErrorMessage>{error}</ErrorMessage>

      {result && (
        <>
          <section className="card space-y-5">
            <div className="flex flex-wrap items-center gap-5">
              {result.match_percent != null && <MatchRing percent={result.match_percent} />}
              <div className="min-w-0 flex-1">
                <h2 className="text-lg font-semibold text-slate-900">{p.title}</h2>
                <p className="text-sm text-slate-600 capitalize">{p.seniority} level</p>
                {result.match_percent != null ? (
                  <p className="mt-1 text-sm text-slate-700">
                    Your resume covers <strong>{result.matched.length}</strong> of the listed skills
                    (required skills count double).
                  </p>
                ) : (
                  <p className="mt-1 text-sm text-slate-700">
                    <Link to="/resume" className="font-medium text-indigo-700 hover:underline">Upload your resume</Link>{" "}
                    to see your match score.
                  </p>
                )}
              </div>
            </div>

            {result.missing_must.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  {result.has_resume ? "Required, not on your resume" : "Required skills"}
                </h3>
                <Chips items={result.missing_must} tone="bad" />
              </div>
            )}
            {result.missing_nice.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-slate-900">{result.has_resume ? "Nice to have, missing" : "Nice to have"}</h3>
                <Chips items={result.missing_nice} tone="warn" />
              </div>
            )}
            {result.matched.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-slate-900">You already have</h3>
                <Chips items={result.matched} tone="good" />
              </div>
            )}
            {result.advice.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-sm font-semibold text-slate-900">How to prepare</h3>
                <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
                  {result.advice.map((a, i) => <li key={i}>{a}</li>)}
                </ul>
              </div>
            )}
          </section>

          <section className="card space-y-4">
            <h2 className="text-base font-semibold text-slate-900">Mock interview for this job</h2>
            {result.interview_plan.length ? (
              <>
                <p className="text-sm text-slate-600">
                  Questions rotate through: {result.interview_plan.map((s) => s.topic).join(", ")}. Missing skills come first.
                </p>
                <div className="flex flex-wrap items-center gap-3">
                  <div className="inline-flex rounded-lg bg-slate-100 p-1" role="radiogroup" aria-label="Difficulty">
                    {DIFFICULTIES.map((d) => (
                      <button
                        key={d.value}
                        type="button"
                        role="radio"
                        aria-checked={difficulty === d.value}
                        onClick={() => setDifficulty(d.value)}
                        className={`rounded-md px-3 py-1 text-sm font-medium ${difficulty === d.value ? "bg-surface text-slate-900 shadow-sm" : "text-slate-600"}`}
                      >
                        {d.label}
                      </button>
                    ))}
                  </div>
                  <select aria-label="Number of questions" className="input w-auto" value={numQuestions} onChange={(e) => setNumQuestions(Number(e.target.value))}>
                    {[5, 7, 10].map((n) => <option key={n} value={n}>{n} questions</option>)}
                  </select>
                </div>
                <ProctorToggle checked={proctored} onChange={setProctored} id="job-proctored" />
                <button type="button" className="btn-primary w-full py-2.5" onClick={startInterview}>
                  Start interview for {p.title}
                </button>
              </>
            ) : (
              <p className="text-sm text-slate-600">
                None of this posting's skills match our question banks yet. Try a{" "}
                <Link to="/stack" className="font-medium text-indigo-700 hover:underline">custom stack interview</Link> instead.
              </p>
            )}
          </section>
        </>
      )}
    </div>
  );
}
