import { api } from "./client";

export const getCategories = () => api.get("/categories").then((r) => r.data);

export const nextQuestion = (body) => api.post("/questions/next", body).then((r) => r.data);
export const generateQuestion = (body) => api.post("/questions/generate", body).then((r) => r.data);
export const getQuestion = (id) => api.get(`/questions/${id}`).then((r) => r.data);

// The API accepts 1..1800 seconds. A tab left open for over 30 minutes before a typed
// answer used to send more and get the whole answer rejected with a 422.
const MAX_DURATION_SEC = 1800;
function appendDuration(form, durationSec) {
  if (!durationSec) return;
  const secs = Math.min(MAX_DURATION_SEC, Math.max(1, Math.round(durationSec)));
  form.append("duration_sec", String(secs));
}

/** Submit either { answerText } or { audioBlob }. */
export function submitAnswer(questionId, { answerText, audioBlob, durationSec }) {
  const form = new FormData();
  if (audioBlob) {
    const ext = audioBlob.type.includes("mp4") ? "m4a" : audioBlob.type.includes("ogg") ? "ogg" : "webm";
    form.append("audio", audioBlob, `answer.${ext}`);
  } else {
    form.append("answer_text", answerText);
  }
  appendDuration(form, durationSec);
  return api.post(`/attempts/${questionId}/submit`, form).then((r) => r.data);
}

export const getHistory = (params) => api.get("/attempts/history", { params }).then((r) => r.data);
export const getAttempt = (id) => api.get(`/attempts/${id}`).then((r) => r.data);

export const listNotes = () => api.get("/notes").then((r) => r.data);
export const getNote = (topic) => api.get(`/notes/${encodeURIComponent(topic)}`).then((r) => r.data);

export const getAnalytics = () => api.get("/attempts/analytics").then((r) => r.data);

export const startMock = (body) => api.post("/mock/start", body).then((r) => r.data);
export const mockNext = (sessionId, index) => api.post(`/mock/${sessionId}/next`, { index }).then((r) => r.data);
export const finishMock = (sessionId) => api.post(`/mock/${sessionId}/finish`).then((r) => r.data);
export const getMock = (sessionId) => api.get(`/mock/${sessionId}`).then((r) => r.data);
export const listMocks = () => api.get("/mock").then((r) => r.data);

/** Answer a mock-interview question with { answerText } or { audioBlob }. */
export function mockAnswer(sessionId, questionId, { answerText, audioBlob, durationSec }) {
  const form = new FormData();
  form.append("question_id", String(questionId));
  if (audioBlob) {
    const ext = audioBlob.type.includes("mp4") ? "m4a" : audioBlob.type.includes("ogg") ? "ogg" : "webm";
    form.append("audio", audioBlob, `answer.${ext}`);
  } else {
    form.append("answer_text", answerText);
  }
  appendDuration(form, durationSec);
  return api.post(`/mock/${sessionId}/answer`, form).then((r) => r.data);
}

// Job match and review plan
export const analyzeJob = (description) => api.post("/jobs/analyze", { description }).then((r) => r.data);
export const getReviewPlan = () => api.get("/practice/plan").then((r) => r.data);

// Resume
export const getResume = () => api.get("/resume").then((r) => r.data);
export const deleteResume = () => api.delete("/resume");
export function uploadResume(file) {
  const form = new FormData();
  form.append("file", file);
  return api.post("/resume", form, { timeout: 120_000 }).then((r) => r.data);
}
export const resumeQuestion = (body) => api.post("/resume/question", body).then((r) => r.data);
