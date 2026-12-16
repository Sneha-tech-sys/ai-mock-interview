import { useCallback, useEffect, useRef, useState } from "react";
import { formatDuration } from "../utils/format";

// Formats the backend (and Whisper) accept, in order of preference.
// Chrome/Firefox support webm/opus; Safari records audio/mp4.
const MIME_TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];

function pickMimeType() {
  if (typeof MediaRecorder === "undefined") return null;
  return MIME_TYPES.find((t) => MediaRecorder.isTypeSupported(t)) ?? "";
}

function describeMediaError(err) {
  if (!window.isSecureContext) return "Recording needs a secure page (https or localhost).";
  switch (err?.name) {
    case "NotAllowedError":
      return "Microphone access was blocked. Allow it in your browser's site settings, then try again.";
    case "NotFoundError":
      return "No microphone was found. Connect one, or type your answer instead.";
    case "NotReadableError":
      return "Your microphone is being used by another app. Close it and try again.";
    default:
      return "Couldn't start recording. You can type your answer instead.";
  }
}

/**
 * Webcam preview + audio-only recording.
 *
 * The camera feed is shown only to the user (it helps practise eye contact) and is
 * never recorded or uploaded; only the audio track is recorded and sent for
 * transcription. Calls onRecorded(blob, durationSec) when the user accepts a take.
 */
export default function VideoRecorder({ maxSeconds = 300, disabled = false, onRecorded, onRecordingChange }) {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const startedAtRef = useRef(0);
  const timerRef = useRef(null);
  // Latest callback in a ref, so the unmount cleanup below doesn't need it as a dependency.
  const recordingChangeRef = useRef(onRecordingChange);
  useEffect(() => {
    recordingChangeRef.current = onRecordingChange;
  }, [onRecordingChange]);

  const [state, setState] = useState("idle"); // idle | starting | ready | recording | recorded | error
  const [error, setError] = useState("");
  const [hasVideo, setHasVideo] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [take, setTake] = useState(null); // { blob, url, duration }

  const stopTracks = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
  }, []);

  useEffect(
    () => () => {
      clearInterval(timerRef.current);
      if (recorderRef.current?.state === "recording") recorderRef.current.stop();
      recordingChangeRef.current?.(false);
      stopTracks();
    },
    [stopTracks],
  );

  useEffect(() => () => take && URL.revokeObjectURL(take.url), [take]);

  // Attach the stream once the <video> element is on screen.
  useEffect(() => {
    if (videoRef.current && streamRef.current && hasVideo) videoRef.current.srcObject = streamRef.current;
  }, [state, hasVideo]);

  async function startCamera() {
    if (pickMimeType() === null || !navigator.mediaDevices?.getUserMedia) {
      setError("Your browser can't record audio. Try a recent Chrome, Edge, Firefox or Safari, or type your answer.");
      setState("error");
      return;
    }
    setState("starting");
    setError("");
    try {
      let stream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 360 }, audio: true });
      } catch {
        // No camera, or camera blocked: carry on with the microphone only. If the mic is
        // blocked too, this throws and the error is explained below.
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      }
      streamRef.current = stream;
      setHasVideo(stream.getVideoTracks().length > 0);
      setState("ready");
    } catch (err) {
      setError(describeMediaError(err));
      setState("error");
    }
  }

  function startRecording() {
    const audioOnly = new MediaStream(streamRef.current.getAudioTracks());
    const mimeType = pickMimeType();
    const recorder = new MediaRecorder(audioOnly, mimeType ? { mimeType } : undefined);
    chunksRef.current = [];
    recorder.ondataavailable = (e) => e.data.size > 0 && chunksRef.current.push(e.data);
    recorder.onstop = () => {
      clearInterval(timerRef.current);
      recordingChangeRef.current?.(false);
      const duration = (Date.now() - startedAtRef.current) / 1000;
      const blob = new Blob(chunksRef.current, { type: recorder.mimeType || mimeType || "audio/webm" });
      setTake({ blob, url: URL.createObjectURL(blob), duration });
      setState("recorded");
    };
    recorderRef.current = recorder;
    startedAtRef.current = Date.now();
    setElapsed(0);
    recorder.start(1000);
    recordingChangeRef.current?.(true);
    setState("recording");
    timerRef.current = setInterval(() => {
      const secs = (Date.now() - startedAtRef.current) / 1000;
      setElapsed(secs);
      if (secs >= maxSeconds) recorder.stop();
    }, 250);
  }

  function stopRecording() {
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
  }

  function reRecord() {
    setTake(null);
    setElapsed(0);
    setState("ready");
  }

  function submitTake() {
    stopTracks();
    onRecorded(take.blob, take.duration);
  }

  const remaining = Math.max(0, maxSeconds - elapsed);

  return (
    <div className="space-y-4">
      <div className="relative aspect-video overflow-hidden rounded-xl bg-[#05070c] ring-1 ring-slate-200">
        {(state === "ready" || state === "recording" || state === "recorded") && hasVideo ? (
          <video ref={videoRef} autoPlay playsInline muted className="h-full w-full -scale-x-100 object-cover" />
        ) : (
          <div className="flex h-full flex-col items-center justify-center gap-2 px-6 text-center text-white/70">
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true">
              <path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Z" />
              <path d="M19 11a7 7 0 0 1-14 0M12 18v3" />
            </svg>
            <p className="text-sm">
              {state === "idle" && "Answer out loud, like in a real interview."}
              {state === "starting" && "Waiting for permission…"}
              {state === "error" && "Recording unavailable"}
              {(state === "ready" || state === "recording" || state === "recorded") && "Microphone only (no camera found)"}
            </p>
          </div>
        )}

        {state === "recording" && (
          <div className="absolute top-3 left-3 flex items-center gap-2 rounded-full bg-black/60 px-3 py-1 text-xs font-medium text-white">
            <span className="h-2 w-2 animate-pulse rounded-full bg-rose-500" />
            REC {formatDuration(elapsed)}
            <span className="text-white/70">· {formatDuration(remaining)} left</span>
          </div>
        )}
      </div>

      {error && (
        <p role="alert" className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          {error}
        </p>
      )}

      {state === "recorded" && take && (
        <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
          <p className="mb-2 text-xs font-medium text-slate-600">Your recording ({formatDuration(take.duration)}): listen before submitting</p>
          <audio src={take.url} controls className="w-full" />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3">
        {(state === "idle" || state === "error") && (
          <button type="button" className="btn-primary" onClick={startCamera} disabled={disabled}>
            Turn on microphone
          </button>
        )}
        {state === "ready" && (
          <button type="button" className="btn-primary" onClick={startRecording} disabled={disabled}>
            <span className="h-2.5 w-2.5 rounded-full bg-white" /> Start recording
          </button>
        )}
        {state === "recording" && (
          <button type="button" className="btn-danger" onClick={stopRecording}>
            <span className="h-2.5 w-2.5 rounded-sm bg-white" /> Stop
          </button>
        )}
        {state === "recorded" && (
          <>
            <button type="button" className="btn-primary" onClick={submitTake} disabled={disabled}>
              Submit answer
            </button>
            <button type="button" className="btn-secondary" onClick={reRecord} disabled={disabled}>
              Record again
            </button>
          </>
        )}
        <p className="text-xs text-slate-500">
          The camera is only shown to you. Only your voice is sent, to be transcribed.
        </p>
      </div>
    </div>
  );
}
