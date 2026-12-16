import { useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router";
import { finishMock, getMock } from "../api/endpoints";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import ScoreBadge from "../components/ScoreBadge";
import { errorMessage, formatDateTime, formatDuration, scoreBand } from "../utils/format";

const DIFFICULTY_LABEL = { easy: "Easy", medium: "Medium", hard: "Hard" };

const INTEGRITY_STYLE = {
  clean: { label: "Clean", className: "bg-emerald-50 text-emerald-800 ring-emerald-600/20" },
  review: { label: "Needs review", className: "bg-amber-50 text-amber-900 ring-amber-600/20" },
  flagged: { label: "Flagged", className: "bg-rose-50 text-rose-800 ring-rose-600/20" },
};

function IntegritySection({ integrity }) {
  const style = INTEGRITY_STYLE[integrity.level];
  return (
    <section className="card space-y-4" aria-labelledby="integrity-heading">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="integrity-heading" className="text-base font-semibold text-slate-900">Interview integrity</h2>
        <span className={`rounded-full px-3 py-1 text-sm font-semibold ring-1 ring-inset ${style.className}`}>
          {style.label} · {integrity.score}/100
        </span>
      </div>
      <p className="text-sm text-slate-700">{integrity.note}</p>
      {integrity.flags.length > 0 ? (
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-slate-500">
            <tr>
              <th scope="col" className="py-1 font-medium">Signal</th>
              <th scope="col" className="py-1 text-right font-medium">Times</th>
              <th scope="col" className="py-1 text-right font-medium">Total time</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {integrity.flags.map((f) => (
              <tr key={f.type}>
                <td className="py-1.5 text-slate-800">{f.label}</td>
                <td className="py-1.5 text-right tabular-nums">{f.count}</td>
                <td className="py-1.5 text-right tabular-nums text-slate-600">{f.total_ms ? formatDuration(f.total_ms / 1000) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-sm text-slate-500">No integrity signals were detected.</p>
      )}
      {integrity.time_away_sec > 0 && (
        <p className="text-xs text-slate-500">Time away from the interview tab: {formatDuration(integrity.time_away_sec)}.</p>
      )}
    </section>
  );
}

function Tile({ label, value, hint }) {
  return (
    <div className="rounded-lg bg-slate-50 p-4">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-1 text-xl font-semibold text-slate-900 tabular-nums">{value}</dd>
      {hint && <dd className="text-xs text-slate-500">{hint}</dd>}
    </div>
  );
}

function TopicList({ title, topics, empty, category }) {
  return (
    <section className="space-y-2">
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      {topics.length ? (
        <ul className="flex flex-wrap gap-2">
          {topics.map((t) =>
            category ? (
              <li key={t}>
                <Link
                  to={`/category/${category}?topic=${encodeURIComponent(t)}`}
                  className="chip bg-rose-50 text-rose-800 hover:bg-rose-100 print:bg-transparent"
                >
                  {t} · practise →
                </Link>
              </li>
            ) : (
              <li key={t} className="chip bg-emerald-50 text-emerald-800 print:bg-transparent">{t}</li>
            ),
          )}
        </ul>
      ) : (
        <p className="text-sm text-slate-500">{empty}</p>
      )}
    </section>
  );
}

export default function MockReport() {
  const { sessionId } = useParams();
  const location = useLocation();
  const [session, setSession] = useState(null);
  const [error, setError] = useState("");
  const [finishing, setFinishing] = useState(false);

  useEffect(() => {
    getMock(sessionId)
      .then((s) => setSession(s.report || !location.state?.report ? s : { ...s, report: location.state.report }))
      .catch((err) => setError(errorMessage(err, "Couldn't load this report.")));
  }, [sessionId, location.state]);

  async function finishNow() {
    setFinishing(true);
    try {
      const report = await finishMock(sessionId);
      sessionStorage.removeItem(`mock-progress:${sessionId}`);
      setSession((s) => ({ ...s, status: "finished", report }));
    } catch (err) {
      setError(errorMessage(err, "Couldn't finish the interview."));
    } finally {
      setFinishing(false);
    }
  }

  if (error) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <ErrorMessage>{error}</ErrorMessage>
        <Link to="/analytics" className="btn-secondary">Back to analytics</Link>
      </div>
    );
  }
  if (!session || finishing) return <LoadIndicator message={finishing ? "Putting your report card together…" : undefined} />;

  const report = session.report;
  if (!report) {
    return (
      <div className="mx-auto max-w-xl card space-y-4 text-center">
        <h1 className="text-lg font-semibold text-slate-900">This interview isn't finished yet</h1>
        <p className="text-sm text-slate-600">
          {session.questions_served} of {session.num_questions} questions started. Carry on, or finish now and unanswered
          questions count as 0.
        </p>
        {session.status === "in_progress" && (
          <div className="flex justify-center gap-3">
            <Link to={`/mock/${sessionId}`} className="btn-primary">Continue interview</Link>
            <button type="button" className="btn-secondary" onClick={finishNow}>Finish now</button>
          </div>
        )}
      </div>
    );
  }

  const band = scoreBand(report.overall_score);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold tracking-wide text-indigo-700 uppercase">Mock interview report</p>
          <h1 className="text-xl font-semibold sm:text-2xl text-slate-900">
            {session.category_name} · {DIFFICULTY_LABEL[session.difficulty]}
          </h1>
          <p className="text-sm text-slate-500">{formatDateTime(session.started_at)}</p>
        </div>
        <button type="button" className="btn-secondary print:hidden" onClick={() => window.print()}>
          🖨 Print / save as PDF
        </button>
      </div>

      <div className="card space-y-6 print:border-0 print:shadow-none">
        <div className="flex flex-col items-center gap-2 text-center">
          <p className="animate-pop text-4xl font-bold sm:text-5xl text-slate-900 tabular-nums">
            {report.overall_score.toFixed(1)}
            <span className="text-xl font-medium text-slate-500">/10</span>
          </p>
          <span className={`rounded-full px-3 py-1 text-sm font-semibold ring-1 ring-inset ${band.className}`}>{band.label}</span>
          <p className="max-w-md text-sm text-slate-700">{report.verdict}</p>
        </div>

        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Tile label="Answered" value={`${report.answered}/${report.total}`} hint={report.answered < report.total ? "skipped count as 0" : "all questions"} />
          <Tile label="Communication" value={report.avg_communication != null ? `${report.avg_communication}/10` : "—"} />
          <Tile label="Time taken" value={formatDuration(report.duration_sec)} />
          <Tile label="Try next" value={DIFFICULTY_LABEL[report.next_difficulty]} hint="suggested difficulty" />
        </dl>

        <div className="grid gap-6 sm:grid-cols-2">
          <TopicList title="Strong topics" topics={report.strengths} empty="No topic averaged 8 or more this time." />
          <TopicList
            title="Topics to work on"
            topics={report.weak_topics}
            category={session.category}
            empty="No topic averaged 5 or below. Nice."
          />
        </div>

        {report.top_missing_points.length > 0 && (
          <section className="space-y-2">
            <h3 className="text-sm font-semibold text-slate-900">Most important things you missed</h3>
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
              {report.top_missing_points.map((p, i) => (
                <li key={i}>{p}</li>
              ))}
            </ul>
          </section>
        )}
      </div>

      {report.integrity && <IntegritySection integrity={report.integrity} />}

      <section className="card p-0 print:border-0 print:shadow-none">
        <h2 className="px-5 pt-5 pb-3 text-base font-semibold text-slate-900">Question by question</h2>
        <table className="w-full text-left text-sm">
          <thead className="border-y border-slate-200 bg-slate-50 text-xs text-slate-500">
            <tr>
              <th scope="col" className="px-5 py-2 font-medium">#</th>
              <th scope="col" className="py-2 font-medium">Question</th>
              <th scope="col" className="px-5 py-2 text-right font-medium">Score</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {report.questions.map((row) => (
              <tr key={row.index} className="align-top">
                <td className="px-5 py-3 text-slate-500 tabular-nums">{row.index + 1}</td>
                <td className="py-3">
                  {row.attempt_id ? (
                    <Link to={`/attempt/${row.attempt_id}`} className="text-slate-900 hover:text-indigo-700 hover:underline">
                      {row.question_text}
                    </Link>
                  ) : (
                    <span className="text-slate-700">{row.question_text}</span>
                  )}
                  <span className="mt-0.5 block text-xs text-slate-500">{row.topic}</span>
                </td>
                <td className="px-5 py-3 text-right whitespace-nowrap">
                  {row.attempt_id ? <ScoreBadge score={row.score} /> : <span className="chip">Skipped</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <div className="flex flex-wrap justify-center gap-3 print:hidden">
        <Link to={`/category/${session.category}`} className="btn-primary">Practise {session.category_name} again</Link>
        <Link to="/analytics" className="btn-secondary">See all your analytics</Link>
      </div>
    </div>
  );
}
