// Integrity events the browser reports. Keep in sync with backend app/schemas/proctoring.py.
export const EVENT_LABELS = {
  tab_hidden: "Switched tab or minimised the browser",
  window_blur: "Focus moved to another app",
  fullscreen_exit: "Left full screen",
  no_face: "No face in front of the camera",
  multiple_faces: "Another person is in view",
  looking_away: "Looking away from the screen",
  excessive_movement: "Moving around a lot",
  background_voice: "Voice heard while you weren't answering",
  camera_off: "Camera turned off",
  mic_off: "Microphone turned off",
  screen_share_stopped: "Screen sharing stopped",
  screen_share_not_full: "Shared a window instead of the entire screen",
  multiple_monitors: "Second display connected",
  paste: "Pasted text into an answer",
  copy: "Copied question text",
  devtools_shortcut: "Developer-tools shortcut pressed",
};

// Tuning, in milliseconds unless noted. A condition must last this long before it counts,
// so a blink, a sneeze or one bad frame doesn't create an event.
export const TUNING = {
  detectEveryMs: 400,
  noFaceAfterMs: 2500,
  multipleFacesAfterMs: 1000,
  lookingAwayAfterMs: 3000,
  // |nose - eye midpoint| / eye distance above this = head turned (rough yaw).
  yawRatio: 0.38,
  // Face centre jumping more than this (fraction of the frame) is one "big move".
  bigMove: 0.12,
  bigMovesWindowMs: 10_000,
  bigMovesToFlag: 6,
  voiceAfterMs: 1500,
  voiceFloorMultiplier: 3.2,
  voiceMinLevel: 18, // 0..255 average speech-band energy
  cooldownMs: 15_000, // per event type, for the continuous detectors
  flushEveryMs: 5000,
  maxBatch: 50,
};
