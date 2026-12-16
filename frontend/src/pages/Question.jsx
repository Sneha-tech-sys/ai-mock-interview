import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useParams } from "react-router";
import { getCategories, getQuestion, submitAnswer } from "../api/endpoints";
import AnswerInput from "../components/AnswerInput";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import ReadAloudButton from "../components/ReadAloudButton";
import ScoreCard from "../components/ScoreCard";
import useStartQuestion from "../hooks/useStartQuestion";
import { DIFFICULTY_STYLE, errorMessage, formatDuration } from "../utils/format";

function QuestionPage({ id }) {
  const location = useLocation();
  const nav = location.state?.question?.id === Number(id) ? location.state : null;

  const [question, setQuestion] = useState(nav?.question ?? null);
  const [categories, setCategories] = useState([]);
  const [loadError, setLoadError] = useState("");
  const [submitting, setSubmitting] = useState(null); // null | "text" | "audio"
  const [submitError, setSubmitError] = useState("");
  const [result, setResult] = useState(null);
  const [elapsed, setElapsed] = useState(0);
  const [openedAt] = useState(() => Date.now());
  const resultRef = useRef(null);
  const next = useStartQuestion();

  useEffect(() => {
    getCategories().then(setCategories).catch(() => {});
    if (!question) {
      getQuestion(id)
        .then(setQuestion)
        .catch((err) => setLoadError(errorMessage(err, "Couldn't load this question.")));
    }
  }, [id, question]);

  // Elapsed time on the question (used as the answer duration for typed answers).
  useEffect(() => {
    if (result) return undefined;
    const t = setInterval(() => setElapsed((Date.now() - openedAt) / 1000), 1000);
    return () => clearInterval(t);
  }, [result, openedAt]);

  useEffect(() => {
    if (result) resultRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [result]);

  const category = useMemo(() => categories.find((c) => c.id === question?.category_id), [categories, question]);

  async function submit(payload, kind) {
    setSubmitting(kind);
    setSubmitError("");
    try {
      setResult(await submitAnswer(question.id, payload));
    } catch (err) {
      setSubmitError(errorMessage(err, "Couldn't score your answer. Please try again."));
    } finally {
      setSubmitting(null);
    }
  }

  if (loadError) {
    return (
      <div className="space-y-4">
        <ErrorMessage>{loadError}</ErrorMessage>
        <Link to="/dashboard" className="btn-secondary">Back to dashboard</Link>
      </div>
    );
  }
  if (!question) return <LoadIndicator />;
  if (next.loading) return <LoadIndicator message={next.message} fullPage />;

  const categorySlug = nav?.category ?? category?.slug;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center justify-between">
        {categorySlug ? (
          <Link to={`/category/${categorySlug}`} className="text-sm text-slate-500 hover:text-slate-700">
            ← {category?.name ?? "Category"}
          </Link>
        ) : (
          <span />
        )}
        {!result && <span className="text-xs text-slate-500 tabular-nums">⏱ {formatDuration(elapsed)} · suggested {formatDuration(question.estimated_time_sec)}</span>}
      </div>

      <div className="card space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`chip ${DIFFICULTY_STYLE[question.difficulty]}`}>{question.difficulty}</span>
          <span className="chip">{question.topic}</span>
          {nav?.origin === "generated" && <span className="chip bg-indigo-50 text-indigo-700">✨ New question</span>}
          <span className="ml-auto">
            <ReadAloudButton text={question.text} />
          </span>
        </div>
        <h1 className="text-lg leading-snug font-semibold text-slate-900 sm:text-xl">{question.text}</h1>
      </div>

      {!result && (
        <div className="card space-y-4">
          {submitting && (
            <LoadIndicator
              message={submitting === "audio" ? "Transcribing and scoring your answer…" : "Scoring your answer…"}
              detail="This usually takes 5–15 seconds."
            />
          )}
          {/* Hidden, not unmounted, while scoring, so a failed submit keeps the answer. */}
          <div hidden={Boolean(submitting)}>
            <AnswerInput
              maxSeconds={Math.min(600, Math.max(120, question.estimated_time_sec * 2))}
              onSubmit={(payload, kind) => submit({ ...payload, durationSec: kind === "text" ? elapsed : payload.durationSec }, kind)}
            />
          </div>

          <ErrorMessage>{submitError}</ErrorMessage>
        </div>
      )}

      {result && (
        <div ref={resultRef} className="scroll-mt-20 space-y-4">
          <ScoreCard result={result} />
          {result.remaining_evals_today != null && (
            <p className="text-center text-xs text-slate-500">
              {result.remaining_evals_today} scored answer{result.remaining_evals_today === 1 ? "" : "s"} left today.
            </p>
          )}
          <ErrorMessage>{next.error}</ErrorMessage>
          <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:justify-center sm:gap-3">
            {categorySlug && (
              <button
                type="button"
                className="btn-primary"
                onClick={() =>
                  next.start({
                    category: categorySlug,
                    difficulty: result.next_difficulty,
                    topic: nav?.topic,
                    useWebSearch: nav?.useWebSearch,
                  })
                }
              >
                Next question ({result.next_difficulty}) →
              </button>
            )}
            <Link to="/dashboard" className="btn-secondary">Back to dashboard</Link>
          </div>
        </div>
      )}
    </div>
  );
}

/** Remount the page for each question id so state never leaks between questions. */
export default function Question() {
  const { id } = useParams();
  return <QuestionPage key={id} id={id} />;
}
