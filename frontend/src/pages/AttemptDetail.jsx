import { useEffect, useState } from "react";
import { Link, useParams } from "react-router";
import { getAttempt } from "../api/endpoints";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import ScoreCard from "../components/ScoreCard";
import { errorMessage, formatDateTime } from "../utils/format";

function AttemptDetailPage({ id }) {
  const [attempt, setAttempt] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getAttempt(id)
      .then(setAttempt)
      .catch((err) => setError(errorMessage(err, "Couldn't load this answer.")));
  }, [id]);

  if (error) return <ErrorMessage>{error}</ErrorMessage>;
  if (!attempt) return <LoadIndicator />;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <Link to="/history" className="text-sm text-slate-500 hover:text-slate-700">← History</Link>
        <p className="mt-2 text-xs text-slate-500">Answered {formatDateTime(attempt.created_at)}</p>
        <h1 className="mt-1 text-xl font-semibold text-slate-900">{attempt.question_text}</h1>
      </div>
      <ScoreCard result={attempt} />
    </div>
  );
}

export default function AttemptDetail() {
  const { id } = useParams();
  return <AttemptDetailPage key={id} id={id} />;
}
