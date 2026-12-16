import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { deleteResume, getResume, resumeQuestion, startMock, uploadResume } from "../api/endpoints";
import ProctorToggle from "../proctoring/ProctorToggle";
import ErrorMessage from "../components/ErrorMessage";
import LoadIndicator from "../components/LoadIndicator";
import { DIFFICULTIES, errorMessage, formatDate } from "../utils/format";

const ACCEPT = ".pdf,.docx,.txt";
const SKILL_GROUPS = [
  ["languages", "Languages"],
  ["frontend", "Frontend"],
  ["backend", "Backend"],
  ["databases", "Databases"],
  ["devops", "DevOps"],
  ["other_skills", "Other"],
];

function DropZone({ onFile, busy }) {
  const input = useRef(null);
  const [over, setOver] = useState(false);
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        if (e.dataTransfer.files[0]) onFile(e.dataTransfer.files[0]);
      }}
      className={`flex flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-6 py-10 text-center transition ${
        over ? "border-indigo-500 bg-indigo-50" : "border-slate-300"
      }`}
    >
      <span className="text-4xl" aria-hidden="true">📄</span>
      <p className="text-sm text-slate-700">
        Drag your resume here, or{" "}
        <button type="button" className="font-semibold text-indigo-700 hover:underline" onClick={() => input.current?.click()} disabled={busy}>
          choose a file
        </button>
      </p>
      <p className="text-xs text-slate-500">PDF, Word (.docx) or text · up to 5 MB</p>
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        className="sr-only"
        onChange={(e) => {
          if (e.target.files[0]) onFile(e.target.files[0]);
          e.target.value = "";
        }}
      />
    </div>
  );
}

function ChipList({ items }) {
  return (
    <ul className="flex flex-wrap gap-1.5">
      {items.map((s) => (
        <li key={s} className="chip">{s}</li>
      ))}
    </ul>
  );
}

export default function Resume() {
  const navigate = useNavigate();
  const [resume, setResume] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [difficulty, setDifficulty] = useState("medium");
  const [numQuestions, setNumQuestions] = useState(5);
  const [proctored, setProctored] = useState(false);

  useEffect(() => {
    getResume()
      .then(setResume)
      .catch((err) => {
        if (err?.response?.status !== 404) setError(errorMessage(err, "Couldn't load your resume."));
      })
      .finally(() => setLoading(false));
  }, []);

  async function run(label, fn) {
    setBusy(label);
    setError("");
    try {
      await fn();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  }

  const upload = (file) =>
    run("Reading your resume: projects, stack and experience…", async () => {
      setResume(await uploadResume(file));
    });

  const practise = () =>
    run("Writing a question about your resume…", async () => {
      const served = await resumeQuestion({ difficulty });
      navigate(`/question/${served.question.id}`, { state: { question: served.question, origin: "generated" } });
    });

  const mock = () =>
    run("Setting up your resume interview…", async () => {
      const first = await startMock({ mode: "resume", difficulty, num_questions: numQuestions, proctored });
      navigate(`/mock/${first.session_id}`, { state: { first } });
    });

  const remove = () => {
    if (!window.confirm("Delete your resume from this app? Questions already answered stay in your history.")) return;
    run("Deleting…", async () => {
      await deleteResume();
      setResume(null);
    });
  };

  if (loading) return <LoadIndicator />;
  if (busy) return <LoadIndicator message={busy} detail="This can take up to 30 seconds." fullPage />;

  const p = resume?.profile;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold sm:text-2xl text-slate-900">Interview from your resume</h1>
        <p className="mt-1 text-sm text-slate-600">
          Upload your resume and get asked about <em>your</em> projects, stack and experience, like a real interviewer would.
        </p>
      </div>

      <ErrorMessage>{error}</ErrorMessage>

      {!resume ? (
        <div className="card space-y-4">
          <DropZone onFile={upload} busy={Boolean(busy)} />
          <p className="text-xs text-slate-500">
            🔒 We keep only the text, with emails, phone numbers and links removed. The file itself isn't stored, and you can
            delete it any time. Questions about your resume are visible only to you.
          </p>
        </div>
      ) : (
        <>
          <section className="card space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-sm font-semibold text-slate-900">{resume.filename}</p>
                <p className="text-xs text-slate-500">Updated {formatDate(resume.updated_at)} · level: {p.level}</p>
              </div>
              <div className="flex gap-2">
                <label className="btn-secondary cursor-pointer px-3 py-1.5 text-xs">
                  Replace
                  <input type="file" accept={ACCEPT} className="sr-only" onChange={(e) => e.target.files[0] && upload(e.target.files[0])} />
                </label>
                <button type="button" className="btn-secondary px-3 py-1.5 text-xs text-rose-700" onClick={remove}>
                  Delete
                </button>
              </div>
            </div>
            {p.summary && <p className="text-sm text-slate-700">{p.summary}</p>}

            <dl className="grid gap-4 sm:grid-cols-2">
              {SKILL_GROUPS.filter(([k]) => p[k]?.length).map(([k, label]) => (
                <div key={k}>
                  <dt className="mb-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">{label}</dt>
                  <dd>
                    <ChipList items={p[k]} />
                  </dd>
                </div>
              ))}
            </dl>

            {p.projects.length > 0 && (
              <div>
                <h2 className="mb-2 text-xs font-semibold tracking-wide text-slate-500 uppercase">Projects</h2>
                <ul className="grid gap-3 sm:grid-cols-2">
                  {p.projects.map((proj) => (
                    <li key={proj.name} className="rounded-xl border border-slate-200 p-3">
                      <p className="text-sm font-semibold text-slate-900">{proj.name}</p>
                      {proj.description && <p className="mt-1 text-xs text-slate-600">{proj.description}</p>}
                      {proj.stack.length > 0 && <div className="mt-2"><ChipList items={proj.stack} /></div>}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          <section className="card space-y-4">
            <h2 className="text-base font-semibold text-slate-900">Practise</h2>
            <fieldset>
              <legend className="label">Difficulty</legend>
              <div className="mt-1 grid grid-cols-3 gap-2">
                {DIFFICULTIES.map((d) => (
                  <label
                    key={d.value}
                    className={`cursor-pointer rounded-lg border px-3 py-2 text-center text-sm font-medium transition ${
                      difficulty === d.value ? "border-indigo-500 bg-indigo-50 text-indigo-700" : "border-slate-200 text-slate-700"
                    }`}
                  >
                    <input type="radio" name="difficulty" className="sr-only" checked={difficulty === d.value} onChange={() => setDifficulty(d.value)} />
                    {d.label}
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="grid gap-3 sm:grid-cols-2">
              <button type="button" className="btn-primary py-2.5" onClick={practise}>
                One question about my resume
              </button>
              <div className="flex gap-2">
                <select aria-label="Number of questions" className="input w-20" value={numQuestions} onChange={(e) => setNumQuestions(Number(e.target.value))}>
                  {[3, 5, 7, 10].map((n) => (
                    <option key={n} value={n}>{n}</option>
                  ))}
                </select>
                <button type="button" className="btn-secondary flex-1 py-2.5" onClick={mock}>
                  Resume mock interview
                </button>
              </div>
            </div>
            <ProctorToggle checked={proctored} onChange={setProctored} />
            {resume.suggested_stack.length > 0 && (
              <div className="rounded-xl bg-slate-50 p-4">
                <p className="text-sm text-slate-700">
                  We found <strong>{resume.suggested_stack.length}</strong> technologies from your resume that match our question banks.
                </p>
                <Link
                  to="/stack"
                  state={{ preset: resume.suggested_stack }}
                  className="mt-2 inline-block text-sm font-semibold text-indigo-700 hover:underline"
                >
                  Start a mock interview on my stack →
                </Link>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
