import { useState } from "react";
import VideoRecorder from "./VideoRecorder";

const MAX_TEXT = 5000;

/**
 * Speak-or-type answer box. Calls onSubmit(payload, kind) with
 * { audioBlob, durationSec } or { answerText, durationSec }.
 * Give it a `key` per question so it resets between questions.
 */
export default function AnswerInput({ maxSeconds = 300, disabled = false, onSubmit, onRecordingChange }) {
  const [mode, setMode] = useState("speak");
  const [text, setText] = useState("");
  const [openedAt] = useState(() => Date.now());

  return (
    <div className="space-y-4">
      <div role="tablist" aria-label="How do you want to answer?" className="inline-flex rounded-lg bg-slate-100 p-1">
        {[
          ["speak", "🎙 Speak"],
          ["type", "⌨ Type"],
        ].map(([value, label]) => (
          <button
            key={value}
            type="button"
            role="tab"
            aria-selected={mode === value}
            disabled={disabled}
            onClick={() => setMode(value)}
            className={`rounded-md px-4 py-1.5 text-sm font-medium transition ${
              mode === value ? "bg-surface text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {mode === "speak" ? (
        <VideoRecorder
          maxSeconds={maxSeconds}
          disabled={disabled}
          onRecordingChange={onRecordingChange}
          onRecorded={(blob, duration) => onSubmit({ audioBlob: blob, durationSec: duration }, "audio")}
        />
      ) : (
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            onSubmit({ answerText: text.trim(), durationSec: (Date.now() - openedAt) / 1000 }, "text");
          }}
        >
          <label htmlFor="answer" className="sr-only">Your answer</label>
          <textarea
            id="answer"
            rows={8}
            maxLength={MAX_TEXT}
            disabled={disabled}
            className="input resize-y leading-relaxed"
            placeholder="Write your answer as you would say it in the interview…"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <div className="flex items-center justify-between gap-3">
            <span className="text-xs text-slate-500 tabular-nums">{text.length}/{MAX_TEXT}</span>
            <button type="submit" className="btn-primary flex-1 sm:flex-none" disabled={disabled || !text.trim()}>
              Submit answer
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
