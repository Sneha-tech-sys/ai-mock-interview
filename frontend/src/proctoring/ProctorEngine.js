import { api } from "../api/client";
import { EVENT_LABELS, TUNING } from "./events";
import { analyseFrame, loadFaceDetector } from "./faceDetector";

const queueKey = (id) => `proctor-queue:${id}`;
const DEVTOOLS_KEYS = new Set(["I", "J", "C"]);

/**
 * Watches a proctored mock interview in the browser and reports integrity events.
 *
 * Privacy: camera frames and microphone audio are analysed locally and never uploaded.
 * Only event metadata (type, time, duration) is sent. Events wait in localStorage until
 * the server confirms them, so going offline or reloading loses nothing.
 *
 * Honest limits: browser signals can be bypassed by a determined user (a second device,
 * a modified browser). The result is a review aid, not proof of cheating.
 */
export default class ProctorEngine {
  constructor(sessionId, { onStatus, onWarning } = {}) {
    this.sessionId = sessionId;
    this.onStatus = onStatus ?? (() => {});
    this.onWarning = onWarning ?? (() => {});
    this.queue = this.#loadQueue();
    this.questionIndex = 0;
    this.answering = false;
    this.running = false;
    this.stream = null;
    this.screenStream = null;
    this.video = null;
    this.detector = null;
    this.conditions = {}; // type -> { since, firing }
    this.lastFired = {};
    this.bigMoves = [];
    this.lastCentre = null;
    this.detectErrors = 0;
    this.voiceFloor = null;
    this.flushing = null;
    this.listeners = [];
    this.status = {
      camera: "off", mic: "off", detector: "idle", faces: null, fullscreen: false,
      screen: "off", online: navigator.onLine, pending: this.queue.length,
    };
  }

  // ---------- setup (called from the pre-check screen, after a user click)

  async startDevices() {
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("This browser can't use a camera.");
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 360, facingMode: "user" },
      audio: { echoCancellation: true, noiseSuppression: false },
    });
    const [cam] = this.stream.getVideoTracks();
    const [mic] = this.stream.getAudioTracks();
    cam?.addEventListener("ended", () => this.#deviceLost("camera_off", "camera"));
    mic?.addEventListener("ended", () => this.#deviceLost("mic_off", "mic"));
    this.#setStatus({ camera: cam ? "on" : "off", mic: mic ? "on" : "off", detector: "loading" });
    loadFaceDetector()
      .then((d) => {
        this.detector = d;
        this.#setStatus({ detector: "ready" });
      })
      .catch(() => this.#setStatus({ detector: "unavailable" }));
    // Check frames from now on, so the pre-check screen can confirm a face is visible.
    // Until start() this only updates the face count: nothing is warned or reported.
    clearInterval(this.tick);
    this.tick = setInterval(() => this.#detect(), TUNING.detectEveryMs);
    return this.stream;
  }

  attachVideo(el) {
    this.video = el;
    if (el && this.stream && el.srcObject !== this.stream) el.srcObject = this.stream;
  }

  async startScreenShare() {
    const stream = await navigator.mediaDevices.getDisplayMedia({
      video: { displaySurface: "monitor" }, audio: false, monitorTypeSurfaces: "include", surfaceSwitching: "exclude",
    });
    const [track] = stream.getVideoTracks();
    const surface = track.getSettings().displaySurface;
    this.screenStream = stream;
    track.addEventListener("ended", () => {
      this.screenStream = null;
      this.#setStatus({ screen: "off" });
      if (this.running) this.#report("screen_share_stopped");
    });
    const full = !surface || surface === "monitor";
    this.#setStatus({ screen: full ? "on" : "not_full" });
    return full;
  }

  async enterFullscreen() {
    if (!document.fullscreenEnabled || document.fullscreenElement) return;
    try {
      await document.documentElement.requestFullscreen({ navigationUI: "hide" });
    } catch {
      /* refused (e.g. not from a click): the banner offers it again */
    }
  }

  // ---------- running

  start() {
    if (this.running) return;
    this.running = true;
    if (this.status.screen === "not_full") this.#report("screen_share_not_full");
    if (window.screen?.isExtended) this.#report("multiple_monitors");
    this.#startAudio();
    this.#listen(document, "visibilitychange", this.#onVisibility);
    this.#listen(window, "blur", this.#onBlur);
    this.#listen(window, "focus", this.#onFocus);
    this.#listen(document, "fullscreenchange", this.#onFullscreen);
    this.#listen(document, "paste", this.#onPaste, true);
    this.#listen(document, "copy", () => this.#report("copy"), true);
    this.#listen(window, "keydown", this.#onKey, true);
    this.#listen(window, "online", this.#onOnline);
    this.#listen(window, "offline", () => this.#setStatus({ online: false }));
    clearInterval(this.tick);
    this.tick = setInterval(() => this.#detect(), TUNING.detectEveryMs);
    this.flushTimer = setInterval(() => this.flush(), TUNING.flushEveryMs);
    this.#setStatus({ fullscreen: Boolean(document.fullscreenElement) });
  }

  setQuestionIndex(i) {
    this.questionIndex = i;
  }

  /** True while the candidate is recording a spoken answer (their voice is expected then). */
  setAnswering(on) {
    this.answering = on;
    if (on) this.#endCondition("background_voice", performance.now());
  }

  /** Close open conditions, send everything, release camera/mic/screen. */
  async stop() {
    if (this.running) {
      const now = performance.now();
      for (const type of Object.keys(this.conditions)) this.#endCondition(type, now);
    }
    this.running = false;
    clearInterval(this.tick);
    clearInterval(this.flushTimer);
    this.listeners.forEach(([target, name, fn, capture]) => target.removeEventListener(name, fn, capture));
    this.listeners = [];
    this.audioCtx?.close().catch(() => {});
    this.audioCtx = null;
    this.stream?.getTracks().forEach((t) => t.stop());
    this.screenStream?.getTracks().forEach((t) => t.stop());
    this.stream = this.screenStream = null;
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    await this.flush();
  }

  /** Send queued events. Safe to call any time; concurrent calls share one request. */
  flush() {
    if (this.flushing) return this.flushing;
    if (!this.queue.length || !navigator.onLine) return Promise.resolve();
    this.flushing = (async () => {
      try {
        while (this.queue.length) {
          const batch = this.queue.slice(0, TUNING.maxBatch);
          try {
            await api.post(`/mock/${this.sessionId}/proctor-events`, { events: batch });
          } catch (err) {
            const code = err.response?.status;
            // 409/404/422: the server will never take these (finished session, bad data): drop them.
            if (![404, 409, 422].includes(code)) return; // offline or server error: retry later
          }
          this.queue.splice(0, batch.length);
          this.#saveQueue();
        }
      } finally {
        this.flushing = null;
        this.#setStatus({ pending: this.queue.length });
      }
    })();
    return this.flushing;
  }

  // ---------- detectors

  #detect() {
    const now = performance.now();
    this.#detectVoice(now);
    const v = this.video;
    if (!this.detector || !v || v.readyState < 2 || !v.videoWidth || this.status.camera !== "on") return;
    let frame;
    try {
      frame = analyseFrame(this.detector, v, now, TUNING.yawRatio);
      this.detectErrors = 0;
    } catch {
      // A detector that keeps failing (e.g. GPU context lost) mustn't block the interview.
      if (++this.detectErrors >= 10) {
        this.detector = null;
        this.#setStatus({ detector: "unavailable", faces: null });
      }
      return;
    }
    if (frame.faces !== this.status.faces) this.#setStatus({ faces: frame.faces });
    if (!this.running) return; // pre-check: only show the face count
    this.#condition("no_face", frame.faces === 0, TUNING.noFaceAfterMs, now);
    this.#condition("multiple_faces", frame.faces > 1, TUNING.multipleFacesAfterMs, now);
    this.#condition("looking_away", frame.faces === 1 && frame.turned, TUNING.lookingAwayAfterMs, now);

    if (frame.centre) {
      if (this.lastCentre) {
        const moved = Math.hypot(frame.centre.x - this.lastCentre.x, frame.centre.y - this.lastCentre.y);
        if (moved > TUNING.bigMove) this.bigMoves.push(now);
      }
      this.lastCentre = frame.centre;
      this.bigMoves = this.bigMoves.filter((t) => now - t < TUNING.bigMovesWindowMs);
      if (this.bigMoves.length >= TUNING.bigMovesToFlag && this.#cooledDown("excessive_movement", now)) {
        this.bigMoves = [];
        this.#report("excessive_movement", { detail: `${TUNING.bigMovesToFlag}+ large moves in 10s` });
      }
    }
  }

  #startAudio() {
    const [mic] = this.stream?.getAudioTracks() ?? [];
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!mic || !Ctx) return;
    this.audioCtx = new Ctx();
    const source = this.audioCtx.createMediaStreamSource(new MediaStream([mic]));
    this.analyser = this.audioCtx.createAnalyser();
    this.analyser.fftSize = 1024;
    source.connect(this.analyser); // not connected to the speakers
    this.freq = new Uint8Array(this.analyser.frequencyBinCount);
    const hzPerBin = this.audioCtx.sampleRate / this.analyser.fftSize;
    this.speechBins = [Math.floor(300 / hzPerBin), Math.ceil(3400 / hzPerBin)];
  }

  #detectVoice(now) {
    if (!this.analyser) return;
    this.analyser.getByteFrequencyData(this.freq);
    const [lo, hi] = this.speechBins;
    let sum = 0;
    for (let i = lo; i <= hi; i++) sum += this.freq[i];
    const level = sum / (hi - lo + 1);
    // Adapt the noise floor only from quiet moments, so speech doesn't raise it.
    if (this.voiceFloor === null) this.voiceFloor = Math.max(4, level);
    else if (level < this.voiceFloor * 1.5) this.voiceFloor = this.voiceFloor * 0.95 + level * 0.05;
    const voice = level > Math.max(TUNING.voiceMinLevel, this.voiceFloor * TUNING.voiceFloorMultiplier);
    this.#condition("background_voice", voice && !this.answering, TUNING.voiceAfterMs, now);
  }

  // ---------- browser events (arrow functions keep `this`)

  #onVisibility = () => {
    if (document.hidden) {
      this.hiddenAt = Date.now();
      this.blurAt = null; // the tab switch covers this focus loss
    } else if (this.hiddenAt) {
      this.#report("tab_hidden", { duration_ms: Date.now() - this.hiddenAt, at: this.hiddenAt });
      this.hiddenAt = null;
    }
  };

  #onBlur = () => {
    if (!document.hidden) this.blurAt = Date.now();
  };

  #onFocus = () => {
    if (!this.blurAt) return;
    const ms = Date.now() - this.blurAt;
    if (ms > 1000) this.#report("window_blur", { duration_ms: ms, at: this.blurAt }); // ignore flickers
    this.blurAt = null;
  };

  #onFullscreen = () => {
    const on = Boolean(document.fullscreenElement);
    if (!on && this.status.fullscreen) this.#report("fullscreen_exit");
    this.#setStatus({ fullscreen: on });
  };

  #onPaste = (e) => {
    const len = e.clipboardData?.getData("text")?.length ?? 0;
    this.#report("paste", { detail: `${len} characters` });
  };

  #onKey = (e) => {
    const k = e.key?.toUpperCase();
    const mod = e.ctrlKey || e.metaKey;
    if (k === "F12" || (mod && (e.shiftKey || e.altKey) && DEVTOOLS_KEYS.has(k)) || (mod && k === "U")) {
      e.preventDefault();
      this.#report("devtools_shortcut");
    }
  };

  #onOnline = () => {
    this.#setStatus({ online: true });
    this.flush();
  };

  // ---------- helpers

  /** Debounced condition: fires a warning once it has lasted `afterMs`, and reports one
   *  event (with how long it lasted) when it ends. */
  #condition(type, active, afterMs, now) {
    const c = this.conditions[type];
    if (active) {
      if (!c) this.conditions[type] = { since: now, wall: Date.now(), firing: false };
      else if (!c.firing && now - c.since >= afterMs) {
        c.firing = true;
        this.#warn(type);
      }
    } else if (c) {
      this.#endCondition(type, now);
    }
  }

  #endCondition(type, now) {
    const c = this.conditions[type];
    delete this.conditions[type];
    if (c?.firing) this.#report(type, { duration_ms: Math.round(now - c.since), at: c.wall, warned: true });
  }

  #cooledDown(type, now) {
    if (now - (this.lastFired[type] ?? -Infinity) < TUNING.cooldownMs) return false;
    this.lastFired[type] = now;
    return true;
  }

  #deviceLost(type, key) {
    this.#setStatus({ [key]: "off" });
    if (this.running) this.#report(type);
  }

  #report(type, { duration_ms = null, detail = null, at = Date.now(), warned = false } = {}) {
    this.queue.push({
      type, at: new Date(at).toISOString(), question_index: this.questionIndex,
      duration_ms: duration_ms == null ? null : Math.min(3_600_000, Math.max(0, Math.round(duration_ms))),
      detail: detail ? String(detail).slice(0, 200) : null,
    });
    if (this.queue.length > 1000) this.queue.splice(0, this.queue.length - 1000); // bounded while offline
    this.#saveQueue();
    this.#setStatus({ pending: this.queue.length });
    if (!warned) this.#warn(type);
  }

  #warn(type) {
    this.onWarning({ id: `${type}-${Date.now()}`, type, label: EVENT_LABELS[type] ?? type, at: Date.now() });
  }

  #setStatus(patch) {
    const next = { ...this.status, ...patch };
    if (Object.keys(patch).some((k) => this.status[k] !== next[k])) {
      this.status = next;
      this.onStatus(next);
    }
  }

  #listen(target, name, fn, capture = false) {
    target.addEventListener(name, fn, capture);
    this.listeners.push([target, name, fn, capture]);
  }

  #loadQueue() {
    try {
      return JSON.parse(localStorage.getItem(queueKey(this.sessionId))) ?? [];
    } catch {
      return [];
    }
  }

  #saveQueue() {
    try {
      if (this.queue.length) localStorage.setItem(queueKey(this.sessionId), JSON.stringify(this.queue));
      else localStorage.removeItem(queueKey(this.sessionId));
    } catch {
      /* storage full or blocked: events stay in memory */
    }
  }
}
