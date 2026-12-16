import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { getCategories, startMock } from "../api/endpoints";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import useStartQuestion from "../hooks/useStartQuestion";
import ProctorToggle from "../proctoring/ProctorToggle";
import { DIFFICULTIES, errorMessage } from "../utils/format";

export default function Category() {
  const { slug } = useParams();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [category, setCategory] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [difficulty, setDifficulty] = useState("easy");
  const [topic, setTopic] = useState(params.get("topic") ?? "");
  const [numQuestions, setNumQuestions] = useState(5);
  const [mockStarting, setMockStarting] = useState(false);
  const [mockError, setMockError] = useState("");
  const [useWebSearch, setUseWebSearch] = useState(false);
  const [proctored, setProctored] = useState(false);
  const { start, loading, message, error } = useStartQuestion();

  useEffect(() => {
    getCategories()
      .then((cats) => {
        const found = cats.find((c) => c.slug === slug);
        if (found) setCategory(found);
        else setLoadError("This category doesn't exist.");
      })
      .catch((err) => setLoadError(errorMessage(err)));
  }, [slug]);

  if (loadError) {
    return (
      <div className="space-y-4">
        <ErrorMessage>{loadError}</ErrorMessage>
        <Link to="/dashboard" className="btn-secondary">Back to dashboard</Link>
      </div>
    );
  }
  if (!category) return <LoadIndicator />;
  if (mockStarting) {
    return <LoadIndicator message="Setting up your mock interview…" detail="Picking the first question. The rest load while you answer." fullPage />;
  }

  async function beginMock() {
    setMockStarting(true);
    setMockError("");
    try {
      const first = await startMock({
        category: slug,
        difficulty,
        num_questions: numQuestions,
        topic: topic.trim() || null,
        use_web_search: useWebSearch,
        proctored,
      });
      navigate(`/mock/${first.session_id}`, { state: { first } });
    } catch (err) {
      setMockError(errorMessage(err, "Couldn't start the mock interview. Please try again."));
      setMockStarting(false);
    }
  }
  if (loading) return <LoadIndicator message={message} detail="New questions are checked so you never get one you've already seen." fullPage />;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <Link to="/dashboard" className="text-sm text-slate-500 hover:text-slate-700">← Dashboard</Link>
        <h1 className="mt-2 text-xl font-semibold sm:text-2xl text-slate-900">{category.name}</h1>
        <p className="mt-1 text-sm text-slate-600">{category.description}</p>
      </div>

      <form
        className="card space-y-6"
        onSubmit={(e) => {
          e.preventDefault();
          start({ category: slug, difficulty, topic, useWebSearch });
        }}
      >
        <fieldset>
          <legend className="label">Difficulty</legend>
          <div className="mt-2 grid gap-3 sm:grid-cols-3">
            {DIFFICULTIES.map((d) => (
              <label
                key={d.value}
                className={`cursor-pointer rounded-lg border p-3 transition has-focus-visible:ring-2 has-focus-visible:ring-indigo-300 ${
                  difficulty === d.value ? "border-indigo-500 bg-indigo-50" : "border-slate-200 hover:border-slate-300"
                }`}
              >
                <input
                  type="radio"
                  name="difficulty"
                  value={d.value}
                  checked={difficulty === d.value}
                  onChange={() => setDifficulty(d.value)}
                  className="sr-only"
                />
                <span className="block text-sm font-semibold text-slate-900">{d.label}</span>
                <span className="mt-0.5 block text-xs text-slate-600">{d.hint}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <div>
          <label htmlFor="topic" className="label">
            Topic <span className="font-normal text-slate-400">(optional, leave empty for a mix)</span>
          </label>
          <input
            id="topic"
            list="topic-options"
            className="input"
            maxLength={100}
            placeholder={category.topics?.length ? `e.g. ${category.topics.slice(0, 2).join(", ")}` : "Any topic"}
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
          />
          <datalist id="topic-options">
            {category.topics?.map((t) => <option key={t} value={t} />)}
          </datalist>
          {category.topics?.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-2">
              {category.topics.map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTopic(topic === t ? "" : t)}
                  aria-pressed={topic === t}
                  className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ring-inset transition ${
                    topic === t ? "bg-indigo-600 text-on-accent ring-indigo-600" : "bg-surface text-slate-700 ring-slate-300 hover:bg-slate-50"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          )}
        </div>

        <label className="flex cursor-pointer items-start gap-3">
          <input
            type="checkbox"
            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-700 focus:ring-indigo-500"
            checked={useWebSearch}
            onChange={(e) => setUseWebSearch(e.target.checked)}
          />
          <span>
            <span className="block text-sm font-medium text-slate-900">Use the latest questions from the web</span>
            <span className="block text-xs text-slate-500">Only used when we write you a new question. A little slower.</span>
          </span>
        </label>

        <ErrorMessage>{error}</ErrorMessage>

        <button type="submit" className="btn-primary w-full py-2.5">
          Start practice question
        </button>
      </form>

      <section className="card space-y-4" aria-labelledby="mock-heading">
        <div>
          <h2 id="mock-heading" className="text-base font-semibold text-slate-900">Mock interview</h2>
          <p className="mt-1 text-sm text-slate-600">
            A timed set of questions with the settings above, back to back, then a report card. Counts as one mock
            interview from your daily allowance; the answers inside it don't use your practice-answer allowance.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label htmlFor="num-questions" className="label">Questions</label>
            <select
              id="num-questions"
              className="input w-28"
              value={numQuestions}
              onChange={(e) => setNumQuestions(Number(e.target.value))}
            >
              {[3, 5, 7, 10].map((n) => (
                <option key={n} value={n}>{n}</option>
              ))}
            </select>
          </div>
          <button type="button" className="btn-secondary flex-1 py-2.5" onClick={beginMock}>
            Start {numQuestions}-question mock interview
          </button>
        </div>
        <ProctorToggle checked={proctored} onChange={setProctored} />
        <ErrorMessage>{mockError}</ErrorMessage>
      </section>
    </div>
  );
}
