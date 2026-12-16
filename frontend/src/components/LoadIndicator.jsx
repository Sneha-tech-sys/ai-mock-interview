export default function LoadIndicator({ message = "Loading…", detail, fullPage = false }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className={`flex flex-col items-center justify-center gap-3 text-center ${fullPage ? "min-h-[60vh]" : "py-12"}`}
    >
      <span className="h-8 w-8 animate-spin rounded-full border-4 border-slate-200 border-t-indigo-500" />
      <p className="text-sm font-medium text-slate-700">{message}</p>
      {detail && <p className="max-w-sm text-xs text-slate-500">{detail}</p>}
    </div>
  );
}
