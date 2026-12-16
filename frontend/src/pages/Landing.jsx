import { Link } from "react-router";
import ThemeToggle from "../components/ThemeToggle";

const FEATURES = [
  {
    icon: "◎",
    title: "Questions you haven't seen",
    body: "A growing bank of real interview questions, plus fresh AI-written ones when you've done them all.",
  },
  {
    icon: "◉",
    title: "Answer out loud",
    body: "Speak your answer like a real interview. We transcribe it and check pace and filler words.",
  },
  {
    icon: "◈",
    title: "Honest, specific feedback",
    body: "A score against what interviewers look for, what you missed, and a model answer.",
  },
  {
    icon: "◷",
    title: "Timed mock interviews",
    body: "Back-to-back questions against the clock, then a report card you can print.",
  },
];

const RUBRIC = [
  ["✓", "Defines a deadlock as a circular wait", "text-emerald-700 bg-emerald-50"],
  ["✓", "Names lock ordering as prevention", "text-emerald-700 bg-emerald-50"],
  ["~", "Lists all four Coffman conditions", "text-amber-800 bg-amber-50"],
];

/** A static preview of a score card, so visitors see what they get. */
function PreviewCard() {
  return (
    <div className="relative">
      <div aria-hidden="true" className="absolute -inset-6 rounded-[2rem] bg-linear-to-br from-accent-from/25 to-accent-to/20 blur-3xl" />
      <div className="card relative space-y-4 p-6" aria-label="Example score card">
        <div className="flex items-center gap-2">
          <span className="chip bg-amber-50 text-amber-800">medium</span>
          <span className="chip">Operating Systems</span>
        </div>
        <p className="font-semibold text-slate-900">What is a deadlock, and how do you prevent one?</p>
        <div className="flex items-center gap-4">
          <div className="grid h-16 w-16 shrink-0 place-items-center rounded-full ring-4 ring-emerald-600/40">
            <span className="text-xl font-bold text-slate-900">8</span>
          </div>
          <p className="text-sm text-slate-600">
            Clear and well structured. Mention <span className="text-slate-900">no preemption</span> to cover all four conditions.
          </p>
        </div>
        <ul className="space-y-1.5">
          {RUBRIC.map(([icon, text, cls]) => (
            <li key={text} className="flex items-center gap-2 text-sm text-slate-700">
              <span className={`grid h-5 w-5 place-items-center rounded text-xs font-bold ${cls}`}>{icon}</span>
              {text}
            </li>
          ))}
        </ul>
        <div className="grid grid-cols-3 gap-2 text-center">
          {[
            ["142", "words / min"],
            ["2", "filler words"],
            ["8/10", "communication"],
          ].map(([v, l]) => (
            <div key={l} className="rounded-lg bg-slate-50 py-2">
              <p className="text-sm font-semibold text-slate-900">{v}</p>
              <p className="text-[11px] text-slate-500">{l}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function Landing() {
  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <span className="flex items-center gap-2 font-semibold text-slate-900">
          <span className="logo-mark h-7 w-7 text-xs">AI</span>
          Mock Interview
        </span>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Link to="/login" className="rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 hover:text-slate-900">
            Log in
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 pt-12 pb-24 sm:pt-20">
        <div className="page-enter grid items-center gap-10 sm:gap-14 lg:grid-cols-[1.1fr_1fr]">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
              <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" /> AI interviewer · voice or text
            </span>
            <h1 className="mt-5 text-3xl leading-[1.1] font-bold text-slate-900 sm:text-6xl">
              Practise interviews until they <span className="text-gradient">feel easy.</span>
            </h1>
            <p className="mt-5 max-w-xl text-lg text-slate-600">
              Programming languages, CS fundamentals, system design and HR questions, with feedback on every answer.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/signup" className="btn-primary px-5 py-2.5">
                Start practising free →
              </Link>
              <Link to="/login" className="btn-secondary px-5 py-2.5">
                I have an account
              </Link>
            </div>
          </div>
          <PreviewCard />
        </div>

        <div className="stagger mt-16 grid gap-4 sm:mt-24 sm:grid-cols-2 sm:gap-5 lg:grid-cols-4">
          {FEATURES.map((f) => (
            <div key={f.title} className="card transition hover:-translate-y-0.5 hover:border-indigo-300">
              <span className="text-gradient text-2xl" aria-hidden="true">{f.icon}</span>
              <h2 className="mt-3 font-semibold text-slate-900">{f.title}</h2>
              <p className="mt-2 text-sm text-slate-600">{f.body}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
