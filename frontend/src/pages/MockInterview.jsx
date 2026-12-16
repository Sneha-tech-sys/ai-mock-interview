import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";
import { finishMock, getMock, mockAnswer, mockNext } from "../api/endpoints";
import AnswerInput from "../components/AnswerInput";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import ReadAloudButton from "../components/ReadAloudButton";
import ScoreBadge from "../components/ScoreBadge";
import ScoreCard from "../components/ScoreCard";
import ProctorCheck from "../proctoring/ProctorCheck";
import ProctorPanel from "../proctoring/ProctorPanel";
import useProctoring from "../proctoring/useProctoring";
import { DIFFICULTY_STYLE, errorMessage, formatDuration } from "../utils/format";

const DEFAULT_BUDGET_SEC = 120;

// Progress survives a page reload: which question the user is on and the scores so far.
const progressKey = (id) => `mock-progress:${id}`;
function loadProgress(id) {
  try {
    return JSON.parse(sessionStorage.getItem(progressKey(id))) ?? {};
  } catch {
    return {};
  }
}
function saveProgress(id, progress) {
  sessionStorage.setItem(progressKey(id), JSON.stringify(progress));
}

function Countdown({ budget, running }) {
  const [elapsed, setElapsed] = useState(0);
  const [startedAt] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return undefined;
    const t = setInterval(() => setElapsed((Date.now() - startedAt) / 1000), 500);
    return () => clearInterval(t);
  }, [running, startedAt]);

  const left = budget - elapsed;
  const over = left <= 0;
  const low = !over && left <= 30;
  return (
    <span
      role="timer"
      aria-live={over ? "polite" : "off"}
      className={`rounded-full px-3 py-1 text-sm font-semibold tabular-nums ring-1 ring-inset ${
        over ? "bg-rose-50 text-rose-700 ring-rose-600/30" : low ? "bg-amber-50 text-amber-800 ring-amber-600/30" : "bg-slate-50 text-slate-700 ring-slate-300"
      }`}
    >
      {over ? `⏱ Time's up (+${formatDuration(-left)})` : `⏱ ${formatDuration(left)} left`}
    </span>
  );
}

function ProgressBar({ index, total, results }) {
  return (
    <ol className="flex gap-1.5" aria-label={`Question ${index + 1} of ${total}`}>
      {Array.from({ length: total }, (_, i) => {
        const done = results[i] !== undefined;
        const skipped = results[i] === null;
        return (
          <li
            key={i}
            title={done ? (skipped ? `Question ${i + 1}: skipped` : `Question ${i + 1}: ${results[i].score}/10`) : `Question ${i + 1}`}
            className={`h-1.5 flex-1 rounded-full ${
              i === index ? "bg-indigo-600" : skipped ? "bg-slate-300" : done ? "bg-indigo-300" : "bg-slate-200"
            }`}
          />
        );
      })}
    </ol>
  );
}

function MockInterviewPage({ sessionId }) {
  const location = useLocation();
  const navigate = useNavigate();
  const first = location.state?.first?.session_id === sessionId ? location.state.first : null;

  const [current, setCurrent] = useState(first);
  const [results, setResults] = useState(() => loadProgress(sessionId).results ?? {}); // index -> {score, attempt_id} | null (skipped)
  const [phase, setPhase] = useState("answering"); // answering | submitting | result | advancing | finishing
  const [submitKind, setSubmitKind] = useState(null);
  const [result, setResult] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const prefetched = useRef({});
  const proctor = useProctoring(sessionId);
  const proctorEngine = proctor.engine;
  const proctored = Boolean(current?.proctored);

  // Coming back to the page (reload, or from the history list): find where the user was.
  useEffect(() => {
    if (current) return;
    let cancelled = false;
    (async () => {
      try {
        const session = await getMock(sessionId);
        if (session.status === "finished") {
          navigate(`/mock/${sessionId}/report`, { replace: true });
          return;
        }
        if (session.status !== "in_progress") {
          setLoadError("This mock interview was cancelled. Start a new one from a category page.");
          return;
        }
        const saved = loadProgress(sessionId).index;
        const index = Math.min(saved ?? Math.max(0, session.questions_served - 1), session.num_questions - 1);
        const q = await mockNext(sessionId, index);
        if (!cancelled) setCurrent(q);
      } catch (err) {
        if (!cancelled) setLoadError(errorMessage(err, "Couldn't load this mock interview."));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [current, navigate, sessionId]);

  useEffect(() => {
    if (current) saveProgress(sessionId, { index: current.index, results });
  }, [current, results, sessionId]);

  useEffect(() => {
    if (current) proctorEngine?.setQuestionIndex(current.index);
  }, [current, proctorEngine]);

  // Fetch the next question while the user answers this one (it may need generating).
  useEffect(() => {
    if (!current) return;
    const nextIndex = current.index + 1;
    if (nextIndex >= current.total || prefetched.current[nextIndex]) return;
    const promise = mockNext(sessionId, nextIndex);
    promise.catch(() => {}); // handled when the user moves on
    prefetched.current[nextIndex] = promise;
  }, [current, sessionId]);

  const isLast = current ? current.index + 1 >= current.total : false;

  const finish = useCallback(async () => {
    setPhase("finishing");
    setError("");
    try {
      // Send every proctoring event first, so the report's integrity section is complete.
      await proctorEngine?.flush();
      const report = await finishMock(sessionId);
      sessionStorage.removeItem(progressKey(sessionId));
      navigate(`/mock/${sessionId}/report`, { replace: true, state: { report } });
    } catch (err) {
      setError(errorMessage(err, "Couldn't finish the interview. Please try again."));
      setPhase(result ? "result" : "answering");
    }
  }, [navigate, proctorEngine, result, sessionId]);

  const advance = useCallback(async () => {
    if (isLast) {
      finish();
      return;
    }
    const nextIndex = current.index + 1;
    setPhase("advancing");
    setError("");
    try {
      let next;
      try {
        next = await (prefetched.current[nextIndex] ?? mockNext(sessionId, nextIndex));
      } catch {
        next = await mockNext(sessionId, nextIndex); // prefetch failed: one fresh try
      }
      setResult(null);
      setCurrent(next);
      setPhase("answering");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      delete prefetched.current[nextIndex];
      setError(errorMessage(err, "Couldn't load the next question. Please try again."));
      setPhase(result ? "result" : "answering");
    }
  }, [current, finish, isLast, result, sessionId]);

  async function submit(payload, kind) {
    setPhase("submitting");
    setSubmitKind(kind);
    setError("");
    try {
      const r = await mockAnswer(sessionId, current.question.id, payload);
      setResult(r);
      setResults((prev) => ({ ...prev, [current.index]: { score: r.score, attempt_id: r.attempt_id } }));
      setPhase("result");
    } catch (err) {
      setError(errorMessage(err, "Couldn't score your answer. Please try again."));
      setPhase("answering");
    }
  }

  function skip() {
    setResults((prev) => ({ ...prev, [current.index]: null }));
    advance();
  }

  function endEarly() {
    const unanswered = current.total - Object.values(results).filter(Boolean).length;
    if (window.confirm(`End the interview now? ${unanswered} unanswered question${unanswered === 1 ? "" : "s"} will count as 0.`)) {
      finish();
    }
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <ErrorMessage>{loadError}</ErrorMessage>
        <Link to="/dashboard" className="btn-secondary">Back to dashboard</Link>
      </div>
    );
  }
  if (!current) return <LoadIndicator message="Loading your mock interview…" />;
  // Proctored: the check runs again after a reload, since the camera stops with the page.
  if (proctored && !proctor.started) return <ProctorCheck proctor={proctor} onReady={() => {}} />;
  if (phase === "finishing") return <LoadIndicator message="Putting your report card together…" fullPage />;

  const { question, index, total } = current;
  const scored = Object.values(results).filter((r) => r && r.score != null);
  const runningAvg = scored.length ? (scored.reduce((s, r) => s + r.score, 0) / scored.length).toFixed(1) : null;
  const budget = question.estimated_time_sec || DEFAULT_BUDGET_SEC;
  const busy = phase === "submitting" || phase === "advancing";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      {proctored && <ProctorPanel proctor={proctor} />}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold tracking-wide text-indigo-700 uppercase">Mock interview</p>
            <h1 className="text-lg font-semibold text-slate-900">
              Question {index + 1} of {total}
            </h1>
          </div>
          <div className="flex items-center gap-3">
            <span className="text-sm text-slate-600">
              Running score{" "}
              <span className="font-semibold text-slate-900 tabular-nums">{runningAvg ?? "—"}</span>
              {runningAvg && <span className="text-slate-500">/10</span>}
            </span>
            {phase !== "result" && <Countdown key={index} budget={budget} running={phase === "answering"} />}
          </div>
        </div>
        <ProgressBar index={index} total={total} results={results} />
      </div>

      <div className="card space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`chip ${DIFFICULTY_STYLE[question.difficulty]}`}>{question.difficulty}</span>
          <span className="chip">{question.topic}</span>
          {current.origin === "generated" && <span className="chip bg-indigo-50 text-indigo-700">✨ New question</span>}
          <span className="ml-auto">
            <ReadAloudButton key={question.id} text={question.text} />
          </span>
        </div>
        <h2 className="text-lg leading-snug font-semibold text-slate-900 sm:text-xl">{question.text}</h2>
      </div>

      {phase !== "result" && (
        <div className="card space-y-4">
          {phase === "submitting" && (
            <LoadIndicator
              message={submitKind === "audio" ? "Transcribing and scoring your answer…" : "Scoring your answer…"}
              detail="The next question is loading in the background."
            />
          )}
          {phase === "advancing" && <LoadIndicator message="Loading the next question…" />}
          {/* Hidden, not unmounted, while scoring: if it fails the recording or typed text is
              still there to submit again instead of being lost. */}
          {phase !== "advancing" && (
            <div hidden={phase === "submitting"}>
              <AnswerInput
                key={question.id}
                maxSeconds={Math.min(600, budget + 60)}
                onSubmit={submit}
                onRecordingChange={(on) => proctorEngine?.setAnswering(on)}
              />
            </div>
          )}
          <ErrorMessage>{error}</ErrorMessage>
          {phase === "answering" && (
            <div className="flex flex-col-reverse items-stretch gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
              <button type="button" className="py-1 text-sm font-medium text-rose-700 hover:underline" onClick={endEarly}>
                End interview
              </button>
              <button type="button" className="btn-secondary" onClick={skip} disabled={busy}>
                {isLast ? "Skip and finish" : "Skip question →"}
              </button>
            </div>
          )}
        </div>
      )}

      {phase === "result" && result && (
        <div className="space-y-4">
          <div className="card space-y-4">
            <div className="flex flex-wrap items-center gap-3">
              <ScoreBadge score={result.score} size="lg" />
              <span className="chip">Communication {result.communication_score}/10</span>
            </div>
            <p className="text-sm leading-relaxed text-slate-700">{result.simple_explanation}</p>
            {result.missing_points?.length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-slate-900">What you missed</h3>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-700">
                  {result.missing_points.slice(0, 3).map((p, i) => (
                    <li key={i}>{p}</li>
                  ))}
                </ul>
              </div>
            )}
            <details className="rounded-lg border border-slate-200">
              <summary className="cursor-pointer px-4 py-3 text-sm font-semibold text-slate-900">Full feedback and model answer</summary>
              <div className="border-t border-slate-200 p-1">
                <ScoreCard result={result} />
              </div>
            </details>
          </div>
          <ErrorMessage>{error}</ErrorMessage>
          <div className="flex flex-col-reverse items-stretch gap-3 sm:flex-row sm:items-center sm:justify-between">
            <button type="button" className="py-1 text-sm font-medium text-rose-700 hover:underline" onClick={endEarly}>
              End interview
            </button>
            <button type="button" className="btn-primary" onClick={advance} disabled={busy}>
              {isLast ? "Finish and see report" : "Next question →"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default function MockInterview() {
  const { sessionId } = useParams();
  return <MockInterviewPage key={sessionId} sessionId={sessionId} />;
}
