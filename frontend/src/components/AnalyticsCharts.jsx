import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useChartColors } from "../context/ThemeContext";
import { formatDate } from "../utils/format";

// One measure per chart, so one hue and no legend. Colours follow the theme (see ThemeContext).

function TableToggle({ showTable, onToggle, caption }) {
  return (
    <div className="mb-2 flex items-center justify-between gap-3">
      <p className="text-xs text-slate-500">{caption}</p>
      <button type="button" className="shrink-0 text-xs font-medium text-indigo-700 hover:underline" onClick={onToggle}>
        {showTable ? "Show chart" : "Show as table"}
      </button>
    </div>
  );
}

function TooltipBox({ children }) {
  return <div className="max-w-64 rounded-lg border border-slate-200 bg-surface-raised px-3 py-2 text-xs shadow-lg">{children}</div>;
}

const shortWeek = (iso) => new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });

/** Average score per week (the API sends the last 12 weeks that have attempts). */
export function WeeklyTrendChart({ weeks }) {
  const [showTable, setShowTable] = useState(false);
  const { series: SERIES, text: TEXT, textSecondary: TEXT_SECONDARY, grid: GRID, surface: SURFACE, cursor: CURSOR } = useChartColors();
  const AXIS_TICK = { fill: TEXT_SECONDARY, fontSize: 12 };
  const data = weeks.map((w) => ({ ...w, label: shortWeek(w.week_start) }));

  if (data.length < 2) {
    return <p className="py-10 text-center text-sm text-slate-500">Practise across two different weeks to see your weekly trend.</p>;
  }

  return (
    <div>
      <TableToggle
        showTable={showTable}
        onToggle={() => setShowTable((s) => !s)}
        caption="Average score per week, by the Monday the week starts"
      />
      {showTable ? (
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-slate-500">
            <tr>
              <th className="py-1.5 font-medium">Week of</th>
              <th className="py-1.5 text-right font-medium">Answers</th>
              <th className="py-1.5 text-right font-medium">Average</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-slate-700">
            {data.map((d) => (
              <tr key={d.week_start}>
                <td className="py-1.5">{formatDate(d.week_start)}</td>
                <td className="py-1.5 text-right tabular-nums">{d.attempts}</td>
                <td className="py-1.5 text-right font-medium tabular-nums">{d.avg_score}/10</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div className="h-56" role="img" aria-label={`Average score per week over ${data.length} weeks`}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 8, right: 12, bottom: 4, left: -16 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: GRID }} />
              <YAxis domain={[0, 10]} ticks={[0, 2, 4, 6, 8, 10]} tick={AXIS_TICK} tickLine={false} axisLine={false} />
              <Tooltip
                cursor={{ stroke: TEXT_SECONDARY, strokeWidth: 1, strokeDasharray: "3 3" }}
                content={({ active, payload }) =>
                  active && payload?.length ? (
                    <TooltipBox>
                      <p className="font-semibold text-slate-900">Average {payload[0].payload.avg_score}/10</p>
                      <p className="mt-0.5 text-slate-600">
                        Week of {formatDate(payload[0].payload.week_start)} · {payload[0].payload.attempts} answer
                        {payload[0].payload.attempts === 1 ? "" : "s"}
                      </p>
                    </TooltipBox>
                  ) : null
                }
              />
              <Line
                type="linear"
                dataKey="avg_score"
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

/** Value at the bar end, on a surface-coloured backing so the reference line never runs through it. */
function ValueLabel({ x, y, width, height, value, colors }) {
  const text = String(value);
  const w = text.length * 7 + 6;
  const left = x + width + 4;
  const mid = y + height / 2;
  return (
    <g>
      <rect x={left} y={mid - 8} width={w} height={16} fill={colors.surface} />
      <text x={left + 3} y={mid} dominantBaseline="central" fill={colors.text} fontSize={12}>
        {text}
      </text>
    </g>
  );
}

const ROW_HEIGHT = 34;
const COLLAPSED_ROWS = 10;

/**
 * Average score by topic as ranked horizontal bars, weakest first, with the user's
 * overall average as a dashed reference line. (Used instead of a radar chart: bars on a
 * shared baseline are far easier to compare and to read exact values from.)
 */
export function TopicScoreChart({ topics, overallAvg }) {
  const [showTable, setShowTable] = useState(false);
  const [showAll, setShowAll] = useState(false);
  const { series: SERIES, text: TEXT, textSecondary: TEXT_SECONDARY, grid: GRID, surface: SURFACE, cursor: CURSOR } = useChartColors();
  const AXIS_TICK = { fill: TEXT_SECONDARY, fontSize: 12 };

  if (!topics.length) {
    return <p className="py-10 text-center text-sm text-slate-500">Answer a few questions to see your scores by topic.</p>;
  }

  const nameCounts = topics.reduce((m, t) => m.set(t.topic, (m.get(t.topic) ?? 0) + 1), new Map());
  const ranked = [...topics]
    .sort((a, b) => a.avg_score - b.avg_score || b.attempts - a.attempts)
    .map((t) => ({ ...t, label: nameCounts.get(t.topic) > 1 ? `${t.topic} (${t.category_name})` : t.topic }));
  const visible = showAll ? ranked : ranked.slice(0, COLLAPSED_ROWS);
  const hidden = ranked.length - visible.length;

  return (
    <div>
      <TableToggle
        showTable={showTable}
        onToggle={() => setShowTable((s) => !s)}
        caption={`Average score per topic, weakest first${overallAvg != null ? ` · dashed line is your overall average (${overallAvg})` : ""}`}
      />
      {showTable ? (
        <table className="w-full text-left text-sm">
          <thead className="text-xs text-slate-500">
            <tr>
              <th className="py-1.5 font-medium">Topic</th>
              <th className="py-1.5 font-medium">Category</th>
              <th className="py-1.5 text-right font-medium">Answers</th>
              <th className="py-1.5 text-right font-medium">Average</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-slate-700">
            {visible.map((t) => (
              <tr key={`${t.category}/${t.topic}`}>
                <td className="py-1.5">{t.topic}</td>
                <td className="py-1.5">{t.category_name}</td>
                <td className="py-1.5 text-right tabular-nums">{t.attempts}</td>
                <td className="py-1.5 text-right font-medium tabular-nums">{t.avg_score}/10</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <div
          style={{ height: visible.length * ROW_HEIGHT + 32 }}
          role="img"
          aria-label={`Average score for ${visible.length} topics. Weakest: ${visible[0].label}, ${visible[0].avg_score} out of 10.`}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={visible} layout="vertical" margin={{ top: 20, right: 36, bottom: 0, left: 0 }} barSize={20}>
              <CartesianGrid stroke={GRID} horizontal={false} />
              <XAxis type="number" domain={[0, 10]} ticks={[0, 2, 4, 6, 8, 10]} tick={AXIS_TICK} tickLine={false} axisLine={false} />
              <YAxis
                type="category"
                dataKey="label"
                width={170}
                tick={{ fill: TEXT, fontSize: 12 }}
                tickLine={false}
                axisLine={{ stroke: GRID }}
                interval={0}
              />
              <Tooltip
                cursor={{ fill: CURSOR }}
                content={({ active, payload }) =>
                  active && payload?.length ? (
                    <TooltipBox>
                      <p className="font-semibold text-slate-900">
                        {payload[0].payload.topic}: {payload[0].payload.avg_score}/10
                      </p>
                      <p className="mt-0.5 text-slate-600">
                        {payload[0].payload.category_name} · {payload[0].payload.attempts} answer
                        {payload[0].payload.attempts === 1 ? "" : "s"}
                      </p>
                      <p className="text-slate-500">Last practised {formatDate(payload[0].payload.last_attempt_at)}</p>
                    </TooltipBox>
                  ) : null
                }
              />
              {overallAvg != null && (
                <ReferenceLine
                  x={overallAvg}
                  stroke={TEXT_SECONDARY}
                  strokeWidth={1.5}
                  strokeDasharray="4 4"
                  label={{ value: `Your average ${overallAvg}`, position: "top", fill: TEXT_SECONDARY, fontSize: 11 }}
                />
              )}
              <Bar dataKey="avg_score" fill={SERIES} radius={[0, 4, 4, 0]} isAnimationActive={false}>
                <LabelList dataKey="avg_score" content={(props) => <ValueLabel {...props} colors={{ surface: SURFACE, text: TEXT }} />} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {ranked.length > COLLAPSED_ROWS && (
        <button type="button" className="mt-2 text-xs font-medium text-indigo-700 hover:underline" onClick={() => setShowAll((s) => !s)}>
          {showAll ? "Show weakest 10 only" : `Show all ${ranked.length} topics (${hidden} more)`}
        </button>
      )}
    </div>
  );
}
