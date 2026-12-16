import { useCallback, useEffect, useState } from "react";
import ProctorEngine from "./ProctorEngine";

const WARNING_SHOWN_MS = 6000;

/**
 * React wrapper around ProctorEngine. The engine is created by `create()` (from the
 * pre-check "turn on camera" click) and stopped when the page unmounts.
 */
export default function useProctoring(sessionId) {
  const [engine, setEngine] = useState(null);
  const [status, setStatus] = useState(null);
  const [warnings, setWarnings] = useState([]);
  const [started, setStarted] = useState(false);

  const create = useCallback(() => {
    const e = new ProctorEngine(sessionId, {
      onStatus: setStatus,
      onWarning: (w) => {
        setWarnings((prev) => [...prev.slice(-2), w]);
        setTimeout(() => setWarnings((prev) => prev.filter((x) => x.id !== w.id)), WARNING_SHOWN_MS);
      },
    });
    setEngine(e);
    setStatus(e.status);
    e.flush(); // events left from an earlier visit (reload, offline)
    return e;
  }, [sessionId]);

  // Leaving the page: release camera/mic/screen and send what's queued (the rest waits
  // in localStorage for the next visit).
  useEffect(() => () => void engine?.stop(), [engine]);

  const begin = useCallback(() => {
    engine?.start();
    setStarted(true);
  }, [engine]);

  return { engine, status, warnings, started, create, begin };
}
