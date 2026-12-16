/** Opt-in switch for proctored mode on the pages that start a mock interview. */
export default function ProctorToggle({ checked, onChange, id = "proctored" }) {
  return (
    <label htmlFor={id} className="flex cursor-pointer items-start gap-3 rounded-lg p-1">
      <input
        id={id}
        type="checkbox"
        className="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-700 focus:ring-indigo-500"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span>
        <span className="block text-sm font-medium text-slate-900">Proctored, like a real online interview</span>
        <span className="block text-xs text-slate-500">
          Camera, microphone, full screen and tab-switch checks, with an integrity score in your report. Nothing is recorded.
        </span>
      </span>
    </label>
  );
}
