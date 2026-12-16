import { scoreBand } from "../utils/format";

const COVERAGE = {
  covered: { icon: "✓", label: "Covered", className: "text-emerald-700 bg-emerald-50" },
  partial: { icon: "~", label: "Partly covered", className: "text-amber-800 bg-amber-50" },
  missing: { icon: "✕", label: "Missing", className: "text-rose-700 bg-rose-50" },
};

const DIFFICULTY_LABEL = { easy: "Easy", medium: "Medium", hard: "Hard" };

function Section({ title, children }) {
  return (
    <section className="space-y-2">
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      {children}
    </section>
  );
}

function BulletList({ items }) {
  return (
    <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
      {items.map((item, i) => (
        <li key={i}>{item}</li>
      ))}
    </ul>
  );
}

function ScoreDial({ score }) {
  const band = scoreBand(score);
  const radius = 42;
  const circumference = 2 * Math.PI * radius;
  const stroke = score >= 8 ? "#10b981" : score >= 5 ? "#f59e0b" : "#f43f5e";
  return (
    <div className="animate-pop flex flex-col items-center">
      <svg width="112" height="112" viewBox="0 0 112 112" role="img" aria-label={`Score ${score} out of 10, ${band.label}`}>
        <circle cx="56" cy="56" r={radius} fill="none" className="stroke-slate-200" strokeWidth="10" />
        <circle
          cx="56"
          cy="56"
          r={radius}
          fill="none"
          stroke={stroke}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={`${(score / 10) * circumference} ${circumference}`}
          className="animate-draw"
          style={{ "--ring": `0 ${circumference}` }}
          transform="rotate(-90 56 56)"
        />
        <text x="56" y="54" textAnchor="middle" className="fill-slate-900 text-3xl font-bold">
          {score}
        </text>
        <text x="56" y="74" textAnchor="middle" className="fill-slate-500 text-xs">
          out of 10
        </text>
      </svg>
      <span className={`mt-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${band.className}`}>{band.label}</span>
    </div>
  );
}

function SpeechStats({ stats }) {
  const wpm = stats.words_per_minute;
  const pace = wpm == null ? null : wpm < 110 ? "a bit slow" : wpm > 170 ? "a bit fast" : "a good pace";
  const fillers = Object.entries(stats.filler_words || {});
  return (
    <Section title="How you spoke">
      <dl className="grid grid-cols-3 gap-3 text-center">
        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="text-xs text-slate-500">Words</dt>
          <dd className="text-lg font-semibold text-slate-900">{stats.word_count}</dd>
        </div>
        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="text-xs text-slate-500">Words / min</dt>
          <dd className="text-lg font-semibold text-slate-900">{wpm ?? "—"}</dd>
        </div>
        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="text-xs text-slate-500">Filler words</dt>
          <dd className="text-lg font-semibold text-slate-900">{stats.filler_count}</dd>
        </div>
      </dl>
      <p className="text-xs text-slate-500">
        {pace && <>That's {pace} (around 120–160 words per minute is easy to follow). </>}
        {fillers.length > 0 && <>Fillers: {fillers.map(([w, n]) => `"${w}" ×${n}`).join(", ")}.</>}
      </p>
    </Section>
  );
}

export default function ScoreCard({ result }) {
  return (
    <div className="card space-y-6">
      <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-start">
        <ScoreDial score={result.score} />
        <div className="flex-1 space-y-3">
          <div className="flex flex-wrap gap-2 text-xs">
            <span className="chip">Communication {result.communication_score}/10</span>
            <span className="chip">Confidence: {result.confidence_level}</span>
            <span className="chip">Next suggested: {DIFFICULTY_LABEL[result.next_difficulty]}</span>
          </div>
          <p className="text-sm leading-relaxed text-slate-700">{result.simple_explanation}</p>
        </div>
      </div>

      {result.rubric_coverage?.length > 0 && (
        <Section title="What the interviewer was looking for">
          <ul className="space-y-1.5">
            {result.rubric_coverage.map((r, i) => {
              const c = COVERAGE[r.status];
              return (
                <li key={i} className="flex items-start gap-2 text-sm text-slate-700">
                  <span className={`mt-0.5 inline-flex shrink-0 items-center gap-1 rounded px-1.5 text-xs font-semibold ${c.className}`}>
                    <span aria-hidden="true">{c.icon}</span> {c.label}
                  </span>
                  <span>{r.point}</span>
                </li>
              );
            })}
          </ul>
        </Section>
      )}

      {result.improved_answer && (
        <Section title="Your answer, fixed (simple English)">
          <div className="rounded-lg border border-emerald-600/30 bg-emerald-50 p-4">
            <p className="text-sm leading-relaxed whitespace-pre-line text-slate-800">{result.improved_answer}</p>
          </div>
          <p className="text-xs text-slate-500">Read it out loud a couple of times: this is how a strong version of your answer sounds.</p>
        </Section>
      )}

      {result.corrections?.length > 0 && (
        <Section title="What was wrong, and the right answer">
          <ul className="space-y-3">
            {result.corrections.map((c, i) => (
              <li key={i} className="space-y-1.5 rounded-lg border border-slate-200 p-3 text-sm">
                <p className="flex gap-2 text-slate-700">
                  <span className="shrink-0 rounded bg-rose-50 px-1.5 text-xs font-semibold text-rose-700">✕ You said</span>
                  <span>{c.said}</span>
                </p>
                <p className="flex gap-2 text-slate-900">
                  <span className="shrink-0 rounded bg-emerald-50 px-1.5 text-xs font-semibold text-emerald-700">✓ Correct</span>
                  <span>{c.correct}</span>
                </p>
                <p className="pl-1 text-xs text-slate-600">
                  <span className="font-semibold">Why: </span>
                  {c.why}
                </p>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {!result.corrections?.length && result.incorrect_statements?.length > 0 && (
        <Section title="Things that weren't quite right">
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-3">
            <BulletList items={result.incorrect_statements} />
          </div>
        </Section>
      )}

      {result.missing_points?.length > 0 && (
        <Section title="What you missed">
          <BulletList items={result.missing_points} />
        </Section>
      )}

      {result.improvement_tips?.length > 0 && (
        <Section title="Tips for next time">
          <BulletList items={result.improvement_tips} />
        </Section>
      )}

      {result.speech_stats && <SpeechStats stats={result.speech_stats} />}

      <details className="group rounded-lg border border-slate-200 p-4" open>
        <summary className="cursor-pointer text-sm font-semibold text-slate-900">Model answer</summary>
        <p className="mt-3 text-sm leading-relaxed whitespace-pre-line text-slate-700">{result.correct_answer || result.reference_answer}</p>
      </details>

      <details className="rounded-lg border border-slate-200 p-4">
        <summary className="cursor-pointer text-sm font-semibold text-slate-900">
          {result.answer_mode === "audio" ? "What we heard (transcript)" : "Your answer"}
        </summary>
        <p className="mt-3 text-sm whitespace-pre-line text-slate-700">{result.transcript || result.user_answer}</p>
      </details>

      {result.follow_up_question && (
        <div className="rounded-lg bg-indigo-50 p-4">
          <p className="text-xs font-semibold tracking-wide text-indigo-700 uppercase">The interviewer might follow up with</p>
          <p className="mt-1 text-sm text-indigo-950">{result.follow_up_question}</p>
        </div>
      )}
    </div>
  );
}
