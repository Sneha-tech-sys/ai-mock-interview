export default function ErrorMessage({ children, onRetry }) {
  if (!children) return null;
  return (
    <div role="alert" className="flex items-start justify-between gap-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
      <p>{children}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="shrink-0 font-medium underline">
          Try again
        </button>
      )}
    </div>
  );
}
