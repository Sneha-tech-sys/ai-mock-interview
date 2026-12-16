import axios from "axios";

export const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

// The access token lives only in memory (not localStorage), so injected scripts can't
// read it from storage. The refresh token is an httpOnly cookie the browser sends itself.
let accessToken = null;
let onSessionExpired = () => {};

export function setAccessToken(token) {
  accessToken = token;
}

export function setSessionExpiredHandler(fn) {
  onSessionExpired = fn;
}

export const api = axios.create({ baseURL: API_URL, withCredentials: true, timeout: 90_000 });

api.interceptors.request.use((config) => {
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`;
  return config;
});

let refreshPromise = null;

async function requestNewToken() {
  const { data } = await axios.post(`${API_URL}/auth/refresh`, null, { withCredentials: true });
  setAccessToken(data.access_token);
  return data.access_token;
}

/**
 * Get a new access token using the refresh cookie.
 *
 * Calls are de-duplicated within a tab and serialised across tabs: the server rotates
 * the refresh token on every use and treats a reused one as theft (logging the user out
 * everywhere), so two concurrent refreshes with the same cookie must never happen.
 */
export function refreshAccessToken() {
  if (!refreshPromise) {
    const run = () => requestNewToken();
    const locked = navigator.locks?.request ? navigator.locks.request("auth-refresh", run) : run();
    refreshPromise = locked.finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

const NO_RETRY = ["/auth/login", "/auth/signup", "/auth/refresh", "/auth/logout"];

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const shouldRetry =
      error.response?.status === 401 &&
      original &&
      !original._retried &&
      !NO_RETRY.some((path) => original.url?.startsWith(path));

    if (!shouldRetry) return Promise.reject(error);

    original._retried = true;
    try {
      await refreshAccessToken();
      return api(original);
    } catch {
      setAccessToken(null);
      onSessionExpired();
      return Promise.reject(error);
    }
  },
);
