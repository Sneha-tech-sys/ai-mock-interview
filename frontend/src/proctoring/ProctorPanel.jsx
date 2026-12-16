function Dot({ ok, label, title }) {
  return (
    <span className="flex items-center gap-1.5" title={title ?? label}>
      <span className={`h-2 w-2 rounded-full ${ok ? "bg-emerald-500" : "bg-rose-500"}`} aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}

/** Live proctoring status during the interview: camera preview, checks, warnings. */
export default function ProctorPanel({ proctor }) {
  const { engine, status, warnings } = proctor;
  if (!engine || !status) return null;
  const faces = status.faces;
  const faceOk = status.detector !== "ready" || faces === 1;
  const needsFullscreen = document.fullscreenEnabled && !status.fullscreen;

  return (
    <>
      <div aria-live="assertive" className="pointer-events-none fixed inset-x-0 top-16 z-50 flex flex-col items-center gap-2 px-4">
        {warnings.map((w) => (
          <div key={w.id} role="alert" className="pointer-events-auto rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white shadow-lg">
            ⚠ {w.label}. This is noted in your report.
          </div>
        ))}
      </div>

      {needsFullscreen && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900 ring-1 ring-amber-600/20">
          <span>You left full screen. Go back to continue under interview conditions.</span>
          <button type="button" className="btn-secondary py-1.5" onClick={() => engine.enterFullscreen()}>
            Return to full screen
          </button>
        </div>
      )}

      <aside
        aria-label="Proctoring status"
        className="fixed right-3 bottom-20 z-40 w-44 overflow-hidden rounded-xl bg-surface shadow-lg ring-1 ring-slate-200 sm:bottom-4"
      >
        <div className="relative aspect-video bg-[#05070c]">
          <video
            ref={(el) => el && engine.attachVideo(el)}
            autoPlay
            playsInline
            muted
            className="h-full w-full -scale-x-100 object-cover"
          />
          <span className="absolute top-1.5 left-1.5 flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 text-[10px] font-semibold text-white">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-rose-500" /> PROCTORED
          </span>
        </div>
        <div className="grid grid-cols-2 gap-x-2 gap-y-1 p-2 text-[11px] text-slate-700">
          <Dot ok={status.camera === "on"} label="Camera" />
          <Dot ok={status.mic === "on"} label="Mic" />
          <Dot
            ok={faceOk}
            label={faces == null ? "Face" : faces === 1 ? "Face" : faces === 0 ? "No face" : `${faces} faces`}
          />
          <Dot ok={status.fullscreen || !document.fullscreenEnabled} label="Full screen" />
          {status.screen !== "off" && <Dot ok={status.screen === "on"} label="Screen" />}
          <Dot
            ok={status.online}
            label={status.online ? (status.pending ? `Syncing ${status.pending}` : "Synced") : "Offline"}
            title={status.online ? "Events sent to the server" : "Offline: events are saved and sent when you reconnect"}
          />
        </div>
      </aside>
    </>
  );
}
