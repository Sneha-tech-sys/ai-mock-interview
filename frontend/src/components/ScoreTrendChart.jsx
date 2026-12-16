import { useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useChartColors } from "../context/ThemeContext";
import { formatDate } from "../utils/format";

// Single series, so one colour and no legend. Colours follow the theme (see ThemeContext).

function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="max-w-64 rounded-lg border border-slate-200 bg-surface-raised px-3 py-2 text-xs shadow-lg">
      <p className="font-semibold text-slate-900">Score {p.score}/10</p>
      <p className="mt-0.5 line-clamp-2 text-slate-600">{p.question}</p>
      <p className="mt-1 text-slate-500">
        {p.topic} · {formatDate(p.date)}
      </p>
    </div>
  );
}

/** Scores of the user's recent attempts, oldest to newest. `attempts` arrive newest first. */
export default function ScoreTrendChart({ attempts }) {
  const [showTable, setShowTable] = useState(false);
  const { series: SERIES, textSecondary: TEXT_SECONDARY, grid: GRID, surface: SURFACE } = useChartColors();
  const data = attempts
    .filter((a) => a.score !== null)
    .slice(0, 20)
    .reverse()
    .map((a, i) => ({ n: i + 1, score: a.score, date: a.created_at, topic: a.topic, question: a.question_text }));

  if (data.length < 2) {
    return <p className="py-10 text-center text-sm text-slate-500">Answer a couple of questions to see your score trend.</p>;
  }

  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <p className="text-xs text-slate-500">Last {data.length} scored answers, oldest to newest</p>
        <button type="button" className="text-xs font-medium text-indigo-700 hover:underline" onClick={() => setShowTable((s) => !s)}>
          {showTable ? "Show chart" : "Show as table"}
        </button>
      </div>

      {showTable ? (
        <div className="max-h-64 overflow-y-auto">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-surface text-xs text-slate-500">
              <tr>
                <th className="py-1.5 font-medium">#</th>
                <th className="py-1.5 font-medium">Date</th>
                <th className="py-1.5 font-medium">Topic</th>
                <th className="py-1.5 text-right font-medium">Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {data.map((d) => (
                <tr key={d.n}>
                  <td className="py-1.5">{d.n}</td>
                  <td className="py-1.5">{formatDate(d.date)}</td>
                  <td className="py-1.5">{d.topic}</td>
                  <td className="py-1.5 text-right font-medium">{d.score}/10</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="h-64" role="img" aria-label={`Score trend over your last ${data.length} answers`}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 8, right: 12, bottom: 4, left: -16 }}>
              <CartesianGrid stroke={GRID} strokeDasharray="0" vertical={false} />
              <XAxis
                dataKey="n"
                tick={{ fill: TEXT_SECONDARY, fontSize: 12 }}
                tickLine={false}
                axisLine={{ stroke: GRID }}
              />
              <YAxis
                domain={[0, 10]}
                ticks={[0, 2, 4, 6, 8, 10]}
                tick={{ fill: TEXT_SECONDARY, fontSize: 12 }}
                tickLine={false}
                axisLine={false}
              />
              <Tooltip content={<ChartTooltip />} cursor={{ stroke: TEXT_SECONDARY, strokeWidth: 1, strokeDasharray: "3 3" }} />
              <Line
                type="linear"
                dataKey="score"
                stroke={SERIES}
                strokeWidth={2}
                dot={{ r: 4, fill: SERIES, stroke: SURFACE, strokeWidth: 2 }}
                activeDot={{ r: 6, fill: SERIES, stroke: SURFACE, strokeWidth: 2 }}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
