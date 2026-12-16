import { useEffect, useState } from "react";
import { Link } from "react-router";
import { getAnalytics, listMocks } from "../api/endpoints";
import { TopicScoreChart, WeeklyTrendChart } from "../components/AnalyticsCharts";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import ScoreBadge from "../components/ScoreBadge";
import { errorMessage, formatDate, formatDateTime } from "../utils/format";

const STATUS_LABEL = { in_progress: "In progress", finished: "Finished", abandoned: "Cancelled" };
const DIFFICULTY_LABEL = { easy: "Easy", medium: "Medium", hard: "Hard" };

function StatTile({ label, value, hint }) {
  return (
    <div className="card">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold sm:text-3xl text-slate-900 tabular-nums">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

function GroupTable({ title, rows }) {
  return (
    <section className="card">
      <h2 className="text-base font-semibold text-slate-900">{title}</h2>
      {rows.length ? (
        <table className="mt-3 w-full text-left text-sm">
          <thead className="text-xs text-slate-500">
            <tr>
              <th scope="col" className="py-1.5 font-medium">{title.replace("By ", "").replace(/^./, (c) => c.toUpperCase())}</th>
              <th scope="col" className="py-1.5 text-right font-medium">Answers</th>
              <th scope="col" className="py-1.5 text-right font-medium">Average</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-slate-700">
            {rows.map((r) => (
              <tr key={r.key}>
                <td className="py-2">{r.label}</td>
                <td className="py-2 text-right tabular-nums">{r.attempts}</td>
                <td className="py-2 text-right">
                  <ScoreBadge score={r.avg_score} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="mt-3 text-sm text-slate-500">Nothing yet.</p>
      )}
    </section>
  );
}

function TopicRows({ topics, practise }) {
  return (
    <ul className="mt-3 divide-y divide-slate-100">
      {topics.map((t) => (
        <li key={`${t.category}/${t.topic}`} className="flex items-center justify-between gap-3 py-2.5">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-slate-900">{t.topic}</p>
            <p className="text-xs text-slate-500">
              {t.category_name} · {t.attempts} answer{t.attempts === 1 ? "" : "s"} · last {formatDate(t.last_attempt_at)}
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-3">
            <ScoreBadge score={t.avg_score} />
            {practise && (
              <Link to={`/category/${t.category}?topic=${encodeURIComponent(t.topic)}`} className="btn-secondary px-3 py-1.5 text-xs">
                Practise this
              </Link>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

export default function Analytics() {
  const [data, setData] = useState(null);
  const [mocks, setMocks] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    getAnalytics()
      .then(setData)
      .catch((err) => setError(errorMessage(err, "Couldn't load your analytics.")));
    listMocks().then(setMocks).catch(() => {});
  }, []);

  if (error) return <ErrorMessage>{error}</ErrorMessage>;
  if (!data) return <LoadIndicator message="Crunching your numbers…" />;

  if (data.total_attempts === 0) {
    return (
      <div className="mx-auto max-w-xl card space-y-3 text-center">
        <h1 className="text-lg font-semibold text-slate-900">No answers yet</h1>
        <p className="text-sm text-slate-600">Answer a few questions and your scores by topic, weak areas and trends show up here.</p>
        <Link to="/dashboard" className="btn-primary">Start practising</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold sm:text-2xl text-slate-900">Analytics</h1>
        <p className="mt-1 text-sm text-slate-600">How you're doing across topics, and where to focus next.</p>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatTile label="Answers" value={data.total_attempts} hint={`${data.attempts_last_7_days} in the last 7 days`} />
        <StatTile label="Average score" value={data.avg_score ?? "—"} hint="out of 10" />
        <StatTile label="Communication" value={data.avg_communication ?? "—"} hint="average, out of 10" />
        <StatTile label="Mock interviews" value={data.mock_interviews_completed} hint="completed" />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <section className="card">
          <h2 className="text-base font-semibold text-slate-900">Focus on these</h2>
          <p className="text-xs text-slate-500">Topics where you average below 6</p>
          {data.weak_topics.length ? (
            <TopicRows topics={data.weak_topics} practise />
          ) : (
            <p className="mt-3 text-sm text-slate-500">No weak topics right now. Try a harder difficulty.</p>
          )}
        </section>
        <section className="card">
          <h2 className="text-base font-semibold text-slate-900">Your strengths</h2>
          <p className="text-xs text-slate-500">Topics where you average 8 or more</p>
          {data.strong_topics.length ? (
            <TopicRows topics={data.strong_topics} />
          ) : (
            <p className="mt-3 text-sm text-slate-500">Keep going: topics you average 8+ on will show up here.</p>
          )}
        </section>
      </div>

      <section className="card">
        <h2 className="mb-1 text-base font-semibold text-slate-900">Score by topic</h2>
        <TopicScoreChart topics={data.by_topic} overallAvg={data.avg_score} />
      </section>

      <section className="card">
        <h2 className="mb-1 text-base font-semibold text-slate-900">Weekly trend</h2>
        <WeeklyTrendChart weeks={data.weekly} />
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <GroupTable title="By category" rows={data.by_category} />
        <GroupTable title="By difficulty" rows={data.by_difficulty} />
      </div>

      <section className="card">
        <h2 className="text-base font-semibold text-slate-900">Mock interviews</h2>
        {mocks.length ? (
          <ul className="mt-3 divide-y divide-slate-100">
            {mocks.map((m) => (
              <li key={m.id}>
                <Link
                  to={m.status === "in_progress" ? `/mock/${m.id}` : `/mock/${m.id}/report`}
                  className="-mx-2 flex items-center justify-between gap-3 rounded-lg px-2 py-2.5 hover:bg-slate-50"
                >
                  <div>
                    <p className="text-sm font-medium text-slate-900">
                      {m.category_name} · {DIFFICULTY_LABEL[m.difficulty]} · {m.num_questions} questions
                    </p>
                    <p className="text-xs text-slate-500">{formatDateTime(m.started_at)}</p>
                  </div>
                  {m.status === "finished" ? (
                    <ScoreBadge score={m.overall_score} />
                  ) : (
                    <span className="chip">{STATUS_LABEL[m.status]}{m.status === "in_progress" ? " · continue →" : ""}</span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-sm text-slate-500">
            No mock interviews yet. Open any category from the <Link to="/dashboard" className="text-indigo-700 hover:underline">dashboard</Link> to start one.
          </p>
        )}
      </section>
    </div>
  );
}
