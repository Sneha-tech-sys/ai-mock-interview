import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { nextQuestion } from "../api/endpoints";
import { errorMessage } from "../utils/format";

/**
 * Fetch the next question (unseen stored one, or a freshly generated one) and open it.
 * The message changes after a moment because generation can take several seconds.
 */
export default function useStartQuestion() {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const start = useCallback(
    async ({ category, difficulty, topic, useWebSearch }) => {
      setLoading(true);
      setError("");
      setMessage("Finding a question you haven't seen…");
      timer.current = setTimeout(
        () => setMessage(useWebSearch ? "Generating a fresh question with the latest web results…" : "Generating a fresh question just for you…"),
        2500,
      );
      try {
        const served = await nextQuestion({
          category,
          difficulty,
          topic: topic?.trim() || null,
          use_web_search: Boolean(useWebSearch),
        });
        navigate(`/question/${served.question.id}`, {
          state: { question: served.question, origin: served.origin, category, difficulty, topic, useWebSearch },
        });
      } catch (err) {
        setError(errorMessage(err, "Couldn't get a question. Please try again."));
        setLoading(false);
      } finally {
        clearTimeout(timer.current);
      }
    },
    [navigate],
  );

  return { start, loading, message, error };
}
