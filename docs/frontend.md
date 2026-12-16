# Frontend

A React single-page app in `frontend/`, built with Vite, styled with Tailwind CSS v4.
It works on desktop and, with the bottom tab bar, like an app on phones and tablets.

- [React 19](#react-19)
- [Vite](#vite)
- [React Router](#react-router)
- [Tailwind CSS v4 and the theme](#tailwind-css-v4-and-the-theme)
- [Responsive and mobile](#responsive-and-mobile)
- [Animations](#animations)
- [Axios and auth](#axios-and-auth)
- [Recharts](#recharts)
- [Markdown notes](#markdown-notes)
- [Browser APIs](#browser-apis)
- [ESLint](#eslint)
- [Recipes](#recipes)

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173 (API at VITE_API_URL, default http://localhost:8000)
npm run lint
npm run build      # → dist/
```

---

## React 19

**Structure**

| Folder | Contains |
|---|---|
| `src/pages/` | one component per route (Dashboard, Category, Question, MockInterview, MockReport, Stack, Resume, History, AttemptDetail, Analytics, NotesList, Note, Profile, Landing, Login, Signup, NotFound) |
| `src/components/` | shared pieces: Layout, Navbar, BottomNav, ScoreCard, AnswerInput, VideoRecorder, charts, ThemeToggle… |
| `src/context/` | `AuthContext` (user, login/logout, session restore) and `ThemeContext` (light/dark, chart colours) |
| `src/hooks/` | `useStartQuestion` (start a question and navigate to it) |
| `src/api/` | `client.js` (Axios + token refresh) and `endpoints.js` (one function per API call) |
| `src/utils/` | formatting helpers |

**Conventions**
- Plain function components and hooks, with no state library. Server data is fetched
  in `useEffect` per page, and shared state lives in the two contexts.
- **Keyed remounts** reset a page completely when its id changes (for example
  `<QuestionPage key={id} />`), so state never leaks between questions.
- `StrictMode` is on, so effects run twice in development. Code is written to cope
  with that (cleanups, de-duplicated refresh).
- Heavy pages are **lazy-loaded**: Analytics, Note and the dashboard chart are split
  out with `lazy()`, so the first load stays small.

Docs: https://react.dev/

---

## Vite

**What:** the dev server (instant reload) and production bundler.

**Config:** [`vite.config.js`](../frontend/vite.config.js) uses the React plugin and
`@tailwindcss/vite`.

**Environment:** `VITE_API_URL` is the API base URL, read at **build time**.
- `.env`: `VITE_API_URL=http://localhost:8000` for local development.
- Docker image: built with `VITE_API_URL=/api`, so nginx proxies the API on the same
  origin.

Anything starting with `VITE_` ends up in the public JavaScript. Never put secrets there.

Docs: https://vite.dev/

---

## React Router

`BrowserRouter` lives in `main.jsx`, and the routes in `App.jsx`:
- `PublicOnlyRoute` wraps landing, login and signup, and sends signed-in users to the
  dashboard.
- `ProtectedRoute` wraps everything else, and sends signed-out users to login.
- `Layout` renders the navbar, the page (fading in on every navigation) and the mobile
  tab bar.

| Route | Page |
|---|---|
| `/dashboard` | My stack / resume cards, categories, stats, score trend, recent answers |
| `/category/:slug` | difficulty, topic, web search; one question or a mock |
| `/question/:id` | answer by voice or text → score card |
| `/stack` | pick technologies → stack mock interview |
| `/resume` | upload resume, profile, resume question or resume mock |
| `/mock/:id`, `/mock/:id/report` | mock interview and its report |
| `/history`, `/attempt/:id` | past answers |
| `/analytics` | charts, weak and strong topics |
| `/notes`, `/notes/:topic` | study notes |
| `/profile` | account |

nginx falls back to `index.html` for unknown paths, so deep links and reloads work.

Docs: https://reactrouter.com/

---

## Tailwind CSS v4 and the theme

**What:** utility-first CSS. v4 is configured in CSS (no `tailwind.config.js`).

**Where:** [`src/index.css`](../frontend/src/index.css):

- `@theme { … }`: fonts (Inter variable) and **semantic colour tokens**: `canvas`,
  `surface`, `on-accent`, `accent-from/to`, `glow`, plus shadows `shadow-card` and
  `shadow-glow`.
- **Dark mode** uses `@custom-variant dark` on the `.dark` class. Instead of writing
  `dark:` on every element, the `.dark` block **remaps the palette's CSS variables**
  (slate, indigo…), so every component gets both themes for free. It sits inside
  `@media screen`, so printing is always light.
- **Shared classes** are `@utility` blocks: `btn`, `btn-primary`, `btn-secondary`,
  `btn-danger`, `card`, `card-link`, `input`, `label`, `chip`, `logo-mark`,
  `text-gradient`, plus the animation utilities below.
- `@tailwindcss/typography` (`prose`) styles the Markdown notes, with `dark:prose-invert`
  for dark mode.

**Theme switching:** `ThemeContext` stores the choice in `localStorage`.
`public/theme-init.js` applies it **before first paint**, so the page doesn't flash. It's
a separate file because the Content-Security-Policy forbids inline scripts.

**Rules of thumb**
- Use `bg-surface` / `bg-canvas` for backgrounds and `text-on-accent` on gradient
  buttons, not `bg-white`.
- Use `card`, `btn-*` and `input` instead of repeating long class lists.

Docs: https://tailwindcss.com/docs

---

## Responsive and mobile

- **Breakpoints:** phones are the default, then `sm` (640px), `md` (768px), `lg`.
- **Phone scale:** below 640px the root font size is 14.5px. Tailwind sizes are
  rem-based, so text, padding and buttons all shrink together. Form fields stay at
  **16px**, because iOS zooms into smaller inputs.
- **Bottom tab bar** (`BottomNav.jsx`): Home, Stack, Resume, Stats, Notes, below `md`.
  The page has extra bottom padding (`pb-28`) so content clears it.
- **Safe areas:** `viewport-fit=cover` with `env(safe-area-inset-*)` padding, for
  notches and home indicators.
- **Buttons on phones:** main actions are full width and stacked (`flex-col`), then
  side by side from `sm` up.
- **Installable:** `public/manifest.webmanifest` with the SVG favicon, plus
  `apple-mobile-web-app-*` meta tags, so "Add to Home Screen" opens it like an app.

---

## Animations

Defined in `index.css`, small and quick:

| Utility | Effect |
|---|---|
| `page-enter` | page fades up on navigation (set in `Layout`) |
| `stagger` | children fade up one after another (card grids, lists) |
| `card-link` | clickable card lifts 2px on hover (mouse only) and presses in on tap |
| `btn` | every button presses to 97% when tapped |
| `animate-pop` | score number pops in |
| `animate-draw` | score ring draws itself (set `--ring: 0 <circumference>`) |

- They use `animation-fill-mode: backwards`, so **no transform stays behind** after the
  animation. A leftover transform would break `position: fixed` children, such as the
  stack page's bottom bar.
- With **`prefers-reduced-motion: reduce`**, every animation and transition is
  effectively turned off.

---

## Axios and auth

[`src/api/client.js`](../frontend/src/api/client.js):

- One Axios instance with `withCredentials: true`, so the refresh cookie is sent.
- The **access token lives in memory only** (never `localStorage`), and an interceptor
  adds `Authorization: Bearer …`.
- On a `401`, it calls `/auth/refresh` once and retries the request. Refreshes are
  **de-duplicated** (one shared promise) and **serialised across tabs** with the Web
  Locks API, because the server treats a reused refresh token as theft.
- On page load, `AuthContext` restores the session by calling refresh.

Add new calls to [`src/api/endpoints.js`](../frontend/src/api/endpoints.js) instead of
calling Axios inside components.

Docs: https://axios-http.com/docs/intro

---

## Recharts

**Where:**
- `ScoreTrendChart.jsx` (dashboard): a line chart of recent scores.
- `AnalyticsCharts.jsx`: score by topic as a ranked horizontal bar chart (weakest
  first, with your average as a dashed line), the weekly trend, and the category and
  difficulty breakdowns.

**Colours** come from `useChartColors()` in `ThemeContext`, with separate palettes for
light and dark, checked for contrast against each background.

Every chart has a **"Show as table"** view, for accessibility and exact numbers. Radar
charts were left out on purpose: they're hard to read, and their shape depends on topic
order.

Docs: https://recharts.org/

---

## Markdown notes

`Note.jsx` renders note Markdown with:
- `react-markdown` (safe by default: raw HTML isn't rendered)
- `remark-gfm` (tables, task lists)
- `rehype-highlight` with highlight.js (`github-dark` theme) for code blocks

Docs: https://github.com/remarkjs/react-markdown · https://highlightjs.org/

---

## Browser APIs

| API | Used in | For |
|---|---|---|
| `MediaRecorder` + `getUserMedia` | `VideoRecorder.jsx` | records the **audio** of spoken answers (webm/opus, or mp4 on Safari). The camera is only a preview and never uploaded. |
| `speechSynthesis` | `ReadAloudButton.jsx` | "Read aloud" for questions |
| Web Locks | `api/client.js` | one token refresh at a time across tabs |
| `localStorage` | theme, "My stack" selection | |

nginx's `Permissions-Policy` allows the microphone and camera on this site only.

---

## ESLint

Flat config in [`eslint.config.js`](../frontend/eslint.config.js): `@eslint/js`
recommended, `react-hooks` (rules of hooks, exhaustive deps) and `react-refresh`.
`npm run lint` must pass, because CI runs it.

Docs: https://eslint.org/docs/latest/

---

## Recipes

**Add a page**
1. Create `src/pages/MyPage.jsx`.
2. Add a `<Route>` inside the protected layout in `App.jsx`.
3. Optionally add a link in `Navbar.jsx` and, for a main section, a tab in
   `BottomNav.jsx` (5 tabs fit).
4. Use `card`, `btn-*` and `stagger`, and headings with `text-xl sm:text-2xl`.

**Call a new endpoint**
1. Add a function to `endpoints.js`:
   ```js
   export const getThing = (id) => api.get(`/things/${id}`).then((r) => r.data);
   ```
2. Use it in the page's `useEffect`, and show errors with `<ErrorMessage>`.
