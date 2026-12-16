import { useState } from "react";

function Check({ ok, pending, children }) {
  return (
    <li className="flex items-center gap-2 text-sm">
      <span
        aria-hidden="true"
        className={`grid h-5 w-5 place-items-center rounded-full text-xs font-bold ${
          ok ? "bg-emerald-100 text-emerald-700" : pending ? "bg-slate-100 text-slate-500" : "bg-amber-100 text-amber-800"
        }`}
      >
        {ok ? "✓" : pending ? "…" : "!"}
      </span>
      <span className={ok ? "text-slate-900" : "text-slate-600"}>{children}</span>
    </li>
  );
}

function describeError(err) {
  switch (err?.name) {
    case "NotAllowedError":
      return "Camera or microphone access was blocked. Allow both in your browser's site settings, then try again.";
    case "NotFoundError":
      return "No camera or microphone was found. A proctored interview needs both.";
    case "NotReadableError":
      return "Your camera or microphone is being used by another app. Close it and try again.";
    default:
      return err?.message || "Couldn't turn on the camera.";
  }
}

/** Pre-interview check for proctored mode: consent, camera + mic, one face, optional screen share. */
export default function ProctorCheck({ proctor, onReady }) {
  const { engine, status } = proctor;
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const canShareScreen = Boolean(navigator.mediaDevices?.getDisplayMedia);

  async function turnOn() {
    setBusy(true);
    setError("");
    try {
      await (engine ?? proctor.create()).startDevices();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  }

  async function shareScreen() {
    setError("");
    try {
      const full = await engine.startScreenShare();
      if (!full) setError("You shared a window or tab. Stop sharing and pick “Entire screen” instead.");
    } catch {
      setError("Screen sharing was cancelled.");
    }
  }

  async function start() {
    await engine.enterFullscreen();
    proctor.begin();
    onReady();
  }

  const cameraOn = status?.camera === "on";
  const detector = status?.detector;
  const oneFace = status?.faces === 1;
  const faceOk = oneFace || detector === "unavailable";
  const ready = cameraOn && status?.mic === "on" && faceOk && status?.screen !== "not_full";

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <p className="text-xs font-semibold tracking-wide text-indigo-700 uppercase">Proctored mock interview</p>
        <h1 className="text-xl font-semibold text-slate-900">Before you start</h1>
        <p className="mt-1 text-sm text-slate-600">
          Like a real online interview, this one watches for things an interviewer would notice. You'll see a warning
          when something is detected, and a summary appears in your report.
        </p>
      </div>

      <div className="card space-y-4">
        <div className="relative aspect-video overflow-hidden rounded-xl bg-[#05070c]">
          {cameraOn ? (
            <video
              ref={(el) => el && engine?.attachVideo(el)}
              autoPlay
              playsInline
              muted
              className="h-full w-full -scale-x-100 object-cover"
            />
          ) : (
            <div className="grid h-full place-items-center text-sm text-white/70">Camera is off</div>
          )}
        </div>

        <ul className="space-y-2">
          <Check ok={cameraOn} pending={!status}>Camera on</Check>
          <Check ok={status?.mic === "on"} pending={!status}>Microphone on</Check>
          <Check ok={detector === "ready" || detector === "unavailable"} pending={detector === "loading" || !status}>
            {detector === "unavailable" ? "Face detection isn't available in this browser (other checks still run)" : "Face detection ready"}
          </Check>
          {detector !== "unavailable" && (
            <Check ok={oneFace} pending={!cameraOn || detector !== "ready"}>
              {status?.faces > 1 ? "Only you should be in view" : "Your face is clearly visible (good light, face the screen)"}
            </Check>
          )}
          {canShareScreen && (
            <Check ok={status?.screen === "on"} pending={status?.screen !== "not_full"}>
              Entire screen shared <span className="text-slate-500">(optional, stricter)</span>
            </Check>
          )}
        </ul>

        {error && <p role="alert" className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">{error}</p>}

        <div className="flex flex-wrap gap-3">
          {!cameraOn ? (
            <button type="button" className="btn-primary" onClick={turnOn} disabled={busy}>
              {busy ? "Waiting for permission…" : "Turn on camera and microphone"}
            </button>
          ) : (
            <>
              <button type="button" className="btn-primary" onClick={start} disabled={!ready}>
                Start interview in full screen
              </button>
              {canShareScreen && status?.screen !== "on" && (
                <button type="button" className="btn-secondary" onClick={shareScreen}>
                  Share entire screen
                </button>
              )}
            </>
          )}
        </div>
      </div>

      <details className="card text-sm text-slate-700">
        <summary className="cursor-pointer font-semibold text-slate-900">What is checked, and what is kept</summary>
        <ul className="mt-3 list-disc space-y-1 pl-5">
          <li>Camera: whether a face is visible, more than one person, looking away for long, moving a lot.</li>
          <li>Microphone: voices heard while you're not answering out loud.</li>
          <li>Browser: switching tabs or apps, leaving full screen, pasting text, developer-tools shortcuts, a second display, stopping a screen share.</li>
          <li>
            Everything is analysed on your device. <strong>No video, images or audio from these checks are uploaded or stored</strong>,
            only the event type, time and duration.
          </li>
          <li>Signals can have innocent causes (a notification, poor light), so the report flags them for review; it never fails you on its own.</li>
        </ul>
      </details>
    </div>
  );
}
