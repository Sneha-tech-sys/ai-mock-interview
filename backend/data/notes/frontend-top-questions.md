# Frontend: Top 30 Interview Questions

## React
### 1. What is the virtual DOM and why does React use it?
**Answer:** The virtual DOM is a lightweight JavaScript description of what the UI should look like, made of the elements your components return. When state changes, React renders the affected components again to get a new tree and compares it with the previous one. This comparison is called reconciliation (or diffing). React then applies only the minimal set of changes to the real DOM, which is slow to touch directly. The main benefit is not raw speed but a simple programming model: you describe the UI for the current state and React works out the updates.
**Example:**
```jsx
function Counter() {
  const [count, setCount] = useState(0);
  // On each click React builds a new tree, diffs it,
  // and only updates the text node inside <span>.
  return (
    <div>
      <span>{count}</span>
      <button onClick={() => setCount(count + 1)}>+1</button>
    </div>
  );
}
```
**Common mistake:** Saying the virtual DOM makes React "always faster than plain DOM code"; hand-written DOM updates can be faster, React's win is predictable updates with less effort.

### 2. What are the rules of hooks and why do they exist?
**Answer:** There are two rules. First, call hooks only at the top level of a component or custom hook, never inside loops, conditions, or nested functions. Second, call hooks only from React function components or custom hooks, not from regular functions or class components. React stores hook state in a list per component and matches each call by its order, so the order must be the same on every render. If a hook is skipped on one render, every hook after it reads the wrong state. The `eslint-plugin-react-hooks` plugin checks these rules for you. (The new `use` API is an exception: it can be called inside conditions.)
**Example:**
```jsx
// Wrong: hook order changes when isLoggedIn changes
if (isLoggedIn) {
  const [name, setName] = useState("");
}

// Right: always call the hook, put the condition inside the logic
const [name, setName] = useState("");
if (!isLoggedIn) return <Login />;
```
**Common mistake:** Placing an early `return` above some hook calls, which silently changes the hook order between renders.

### 3. How does useEffect work, and why do we need the cleanup function?
**Answer:** `useEffect` runs code after React has committed the render to the screen, so it is used to sync with things outside React such as subscriptions, timers, or network requests. The dependency array controls when it runs again: no array means after every render, `[]` means only after mount, and `[a, b]` means whenever `a` or `b` changes. The function you return is the cleanup; React calls it before running the effect again and when the component unmounts. Cleanup prevents memory leaks, duplicate listeners, and updates from stale requests. In development with Strict Mode, React runs setup, cleanup, then setup again on mount to help you find missing cleanups.
**Example:**
```jsx
useEffect(() => {
  const controller = new AbortController();
  fetch(`/api/users/${id}`, { signal: controller.signal })
    .then((r) => r.json())
    .then(setUser)
    .catch(() => {});
  return () => controller.abort(); // cancel old request when id changes
}, [id]);
```
**Common mistake:** Leaving values out of the dependency array to "make it run once", which causes stale values and hard-to-find bugs.

### 4. Why do lists in React need keys, and why is using the array index often a bad idea?
**Answer:** Keys tell React which item in a list is which between renders. During reconciliation React matches old and new children by key, so it can keep, move, or remove the right components and their state. A key should be stable and unique among siblings, usually an ID from your data. If you use the index and the list is reordered, filtered, or has items inserted at the start, the indexes shift. React then reuses the wrong component instances, so input values or local state end up attached to the wrong rows.
**Example:**
```jsx
// Good
{todos.map((todo) => <TodoItem key={todo.id} todo={todo} />)}

// Risky if todos can be reordered or deleted
{todos.map((todo, i) => <TodoItem key={i} todo={todo} />)}
```
**Common mistake:** Generating keys with `Math.random()` or `crypto.randomUUID()` during render, which makes every item remount on every render.

### 5. What do useMemo, useCallback, and React.memo do, and when should you use them?
**Answer:** `useMemo` caches the result of a calculation between renders until its dependencies change. `useCallback` caches a function so its identity stays the same between renders. `React.memo` wraps a component so it skips re-rendering when its props are shallowly equal to the previous props. They help when a calculation is truly expensive or when a stable reference is needed by a memoized child or a dependency array. They add complexity and memory cost, so do not wrap everything by default. In 2026 many projects use the React Compiler, which adds this memoization automatically at build time.
**Example:**
```jsx
const visible = useMemo(() => filterTodos(todos, tab), [todos, tab]);
const handleSelect = useCallback((id) => setSelected(id), []);
const Row = React.memo(function Row({ item, onSelect }) { /* ... */ });
```
**Common mistake:** Using `useCallback` on a function passed to a child that is not memoized, which gives no benefit at all.

### 6. What is the difference between controlled and uncontrolled components?
**Answer:** In a controlled component, React state is the source of truth for a form input: you pass `value` and update it in `onChange`. This makes validation, formatting, and conditional UI easy because the current value is always in state. In an uncontrolled component, the DOM keeps the value and you read it when needed, using a ref or the `FormData` from the form submit. Uncontrolled inputs need less code and fewer re-renders, and React 19 form Actions work well with them. Choose controlled when the UI must react to every keystroke, and uncontrolled for simple forms.
**Example:**
```jsx
// Controlled
const [email, setEmail] = useState("");
<input value={email} onChange={(e) => setEmail(e.target.value)} />

// Uncontrolled
<form action={(formData) => save(formData.get("email"))}>
  <input name="email" defaultValue="" />
</form>
```
**Common mistake:** Passing `value` without an `onChange` handler, which makes the input read-only, or switching an input from undefined to a defined value (uncontrolled to controlled).

## Redux
### 7. Explain the Redux data flow and its core principles.
**Answer:** Redux keeps global state in a single store. The UI never changes state directly; it dispatches an action, which is a plain object describing what happened, such as `{ type: "cart/itemAdded", payload: item }`. A reducer is a pure function that takes the current state and the action and returns the next state without mutating the old one. The store saves the new state and notifies subscribed components, which re-render if the data they select has changed. The three principles are: single source of truth, state is read-only (changed only by actions), and changes are made with pure functions.
**Example:**
```js
function counterReducer(state = { value: 0 }, action) {
  switch (action.type) {
    case "counter/incremented":
      return { ...state, value: state.value + 1 };
    default:
      return state;
  }
}
```
**Common mistake:** Doing side effects such as API calls or `Date.now()` inside a reducer, which breaks the "pure function" rule.

### 8. What is Redux Toolkit and why is it the recommended way to write Redux?
**Answer:** Redux Toolkit (RTK) is the official, standard way to write Redux code. `configureStore` sets up the store with good defaults such as the thunk middleware, DevTools, and checks for accidental mutations. `createSlice` generates action creators and the reducer from one object, which removes most boilerplate. Inside `createSlice` reducers you can write code that looks like mutation because RTK uses Immer, which turns those changes into safe immutable updates. RTK also includes `createAsyncThunk`, `createEntityAdapter`, and RTK Query for data fetching. The old `createStore` from the core package is marked deprecated to push people toward RTK.
**Example:**
```js
const cartSlice = createSlice({
  name: "cart",
  initialState: { items: [] },
  reducers: {
    itemAdded(state, action) {
      state.items.push(action.payload); // safe thanks to Immer
    },
  },
});
export const { itemAdded } = cartSlice.actions;
const store = configureStore({ reducer: { cart: cartSlice.reducer } });
```
**Common mistake:** Both mutating `state` and returning a new value in the same Immer reducer; you must do one or the other.

### 9. How do you handle async logic in Redux: thunks vs RTK Query?
**Answer:** Reducers must be pure, so async work happens outside them. A thunk is a function you dispatch that receives `dispatch` and `getState`, so it can call an API and dispatch actions with the result. `createAsyncThunk` generates `pending`, `fulfilled`, and `rejected` actions that you handle in `extraReducers`. RTK Query goes further: you define endpoints once and it generates hooks that handle fetching, caching, loading and error state, deduplication, and refetching. Use RTK Query for server data, and thunks for custom async workflows that are not simple fetches.
**Example:**
```js
export const api = createApi({
  baseQuery: fetchBaseQuery({ baseUrl: "/api" }),
  endpoints: (build) => ({
    getPosts: build.query({ query: () => "posts" }),
  }),
});
export const { useGetPostsQuery } = api;
// In a component:
const { data, isLoading, error } = useGetPostsQuery();
```
**Common mistake:** Copying server data into normal Redux slices by hand and writing loading flags everywhere, when RTK Query (or a similar library) already handles caching.

## Zustand
### 10. What is Zustand and how is it different from Redux Toolkit?
**Answer:** Zustand is a small state management library for React built around hooks. You create a store with `create`, which holds both state and the functions that update it, and you read it in any component with the returned hook. It needs no Provider, no actions or reducers, and very little boilerplate. Redux Toolkit is more structured: it has a strict action-based flow, strong DevTools support, middleware, and RTK Query for server data, which helps large teams. Zustand is a good fit for small to medium apps or for client UI state, while RTK suits big apps that benefit from strict conventions.
**Example:**
```js
import { create } from "zustand";

const useCartStore = create((set) => ({
  items: [],
  addItem: (item) => set((state) => ({ items: [...state.items, item] })),
  clear: () => set({ items: [] }),
}));

const items = useCartStore((state) => state.items);
```
**Common mistake:** Saying Zustand has no immutability rules; `set` still expects you to return new objects, unless you add the Immer middleware.

### 11. How do selectors work in Zustand, and how do you avoid unnecessary re-renders?
**Answer:** When you call the store hook with a selector, the component re-renders only when the selected value changes, compared with `Object.is` by default. If you call the hook with no selector, you subscribe to the whole store and re-render on every change. Selecting a single primitive or a stable reference is safest. If a selector returns a new object or array each time, the comparison always fails; in Zustand v5 this can even cause an infinite render loop error. Wrap such selectors with `useShallow` so the result is compared shallowly.
**Example:**
```js
import { useShallow } from "zustand/react/shallow";

// Re-renders only when count changes
const count = useStore((s) => s.count);

// Picking several fields: compare shallowly
const { name, email } = useStore(
  useShallow((s) => ({ name: s.name, email: s.email }))
);
```
**Common mistake:** Writing `const { a, b } = useStore()` everywhere, which subscribes each component to the entire store.

### 12. When would you choose React Context, Zustand, or Redux Toolkit?
**Answer:** React Context is built in and good for values that change rarely, such as theme, locale, or the current user. Every consumer re-renders when the context value changes, so it is a poor fit for fast-changing global state. Zustand is a light choice for shared client state that changes often, because components subscribe only to the slices they select. Redux Toolkit fits large apps with complex state logic, many developers, and a need for strict patterns, time-travel debugging, and RTK Query. Server data (from APIs) is often better handled by a data-fetching cache like RTK Query or TanStack Query than by any of these.
**Example:**
```text
Theme / locale           -> Context
Modal open, filters, cart in a mid-size app -> Zustand
Large enterprise app with complex flows     -> Redux Toolkit
List of products from the API              -> RTK Query / TanStack Query
```
**Common mistake:** Treating Context as a state management library and putting large, frequently changing state into one context, causing app-wide re-renders.

## Next.js
### 13. What is the difference between SSR, SSG, and ISR?
**Answer:** SSG (Static Site Generation) builds HTML at build time, so pages are very fast and cacheable on a CDN but show data as of the last build. SSR (Server-Side Rendering) builds HTML on every request, so data is always fresh and can depend on the user, but each request costs server time. ISR (Incremental Static Regeneration) serves a static page and regenerates it in the background after a time interval or when you trigger revalidation, which mixes the speed of static with fresher data. In the App Router you do not pick these by function name; a route is static by default and becomes dynamic when it uses request data such as `cookies()` or uncached fetches. `revalidate` settings give ISR-style behavior.
**Example:**
```tsx
// app/blog/[slug]/page.tsx  (ISR-style: regenerate at most every hour)
export const revalidate = 3600;

export default async function Post({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const post = await fetch(`https://cms.example.com/posts/${slug}`).then((r) => r.json());
  return <article>{post.title}</article>;
}
```
**Common mistake:** Using SSR for pages like a marketing homepage that rarely change, adding server cost and latency for no benefit.

### 14. What are React Server Components and Client Components in the Next.js App Router?
**Answer:** In the App Router every component is a Server Component by default. Server Components run only on the server, can be `async`, can read databases or secrets directly, and send no JavaScript for themselves to the browser. Client Components are marked with the `"use client"` directive at the top of a file; they are pre-rendered to HTML and then hydrated in the browser, so they can use state, effects, event handlers, and browser APIs. The `"use client"` line marks a boundary: that file and everything it imports become part of the client bundle. A good pattern is to keep most of the tree on the server and push small interactive pieces into Client Components.
**Example:**
```tsx
// app/products/page.tsx (Server Component)
import AddToCart from "./AddToCart";
export default async function Page() {
  const products = await db.product.findMany();
  return products.map((p) => <div key={p.id}>{p.name}<AddToCart id={p.id} /></div>);
}

// app/products/AddToCart.tsx
"use client";
export default function AddToCart({ id }: { id: string }) {
  return <button onClick={() => addToCart(id)}>Add</button>;
}
```
**Common mistake:** Thinking Client Components render only in the browser; they are also pre-rendered on the server for the first HTML.

### 15. What are the special files in the App Router (page, layout, loading, error, not-found)?
**Answer:** Routes are defined by folders inside `app/`, and a route is only public when the folder has a `page.tsx`. `layout.tsx` wraps its child pages and stays mounted during navigation, so its state is kept and it does not re-render when you move between sibling pages. `loading.tsx` creates a Suspense boundary and shows instant loading UI while the page streams in. `error.tsx` is an error boundary for that segment and must be a Client Component; it receives the error and a function to retry. `not-found.tsx` renders when `notFound()` is called or a route does not match. There is also `route.ts` for API endpoints and `template.tsx`, which is like a layout but remounts on navigation.
**Example:**
```text
app/
  layout.tsx          // root layout with <html> and <body>
  dashboard/
    layout.tsx        // sidebar shared by all dashboard pages
    page.tsx          // /dashboard
    loading.tsx       // skeleton while page loads
    error.tsx         // "use client" error boundary
    settings/page.tsx // /dashboard/settings
```
**Common mistake:** Forgetting `"use client"` in `error.tsx`, or expecting a layout to re-render and refetch on every navigation.

### 16. How do you fetch data in the App Router, and how do you avoid request waterfalls?
**Answer:** In Server Components you fetch data directly with `async`/`await`, using `fetch`, an ORM, or any server library, instead of `useEffect` on the client. This keeps secrets on the server and sends ready HTML to the browser. A waterfall happens when you `await` one request before starting the next even though they do not depend on each other. Start independent requests together and await them with `Promise.all`, or split the UI into components wrapped in `<Suspense>` so each part streams in when its data is ready. Since Next.js 15, `fetch` results are not cached by default, so you choose caching explicitly.
**Example:**
```tsx
export default async function Dashboard() {
  // Parallel, not sequential
  const [user, orders] = await Promise.all([getUser(), getOrders()]);
  return (
    <>
      <Profile user={user} />
      <Suspense fallback={<p>Loading recommendations...</p>}>
        <Recommendations userId={user.id} />
      </Suspense>
    </>
  );
}
```
**Common mistake:** Calling your own Route Handler (`fetch("/api/...")`) from a Server Component instead of calling the data function directly, which adds an extra network hop.

### 17. What are Server Actions (Server Functions) and how do you use them?
**Answer:** Server Actions are async functions marked with `"use server"` that run on the server but can be called from your components, most often through a form's `action` prop. Next.js creates a hidden POST endpoint for each action, so you can update a database without writing an API route. After a mutation you usually call `revalidatePath` or `revalidateTag` to refresh cached data, or `redirect` to navigate. They work with React 19 hooks such as `useActionState` for result and pending state and `useFormStatus` for submit buttons. Because they are public endpoints, you must always check authentication and validate input inside them.
**Example:**
```tsx
// app/todos/actions.ts
"use server";
import { revalidatePath } from "next/cache";

export async function addTodo(formData: FormData) {
  const session = await auth();
  if (!session) throw new Error("Unauthorized");
  const title = String(formData.get("title") ?? "").trim();
  if (!title) return;
  await db.todo.create({ data: { title, userId: session.userId } });
  revalidatePath("/todos");
}

// in a component: <form action={addTodo}><input name="title" /></form>
```
**Common mistake:** Assuming a Server Action is private because it is not in an `api` folder; anyone can call it, so it needs auth checks and validation.

## HTML
### 18. What is semantic HTML and why does it matter?
**Answer:** Semantic HTML means using elements that describe the meaning of the content, such as `<header>`, `<nav>`, `<main>`, `<article>`, `<button>`, and `<label>`, instead of generic `<div>` and `<span>` for everything. Screen readers use these elements to announce landmarks and roles, so users can jump to the navigation or main content. Native elements also come with built-in keyboard support; a `<button>` can be focused and pressed with Enter or Space for free. Search engines understand the page structure better, and the code is easier for other developers to read.
**Example:**
```html
<!-- Not semantic: no keyboard support, no role -->
<div class="btn" onclick="save()">Save</div>

<!-- Semantic -->
<main>
  <article>
    <h1>Post title</h1>
    <button type="button" onclick="save()">Save</button>
  </article>
</main>
```
**Common mistake:** Using a clickable `<div>` and then adding ARIA roles and key handlers by hand, instead of simply using a `<button>` or `<a>`.

### 19. What is the difference between `<script>`, `<script async>`, and `<script defer>`?
**Answer:** A plain `<script>` in the head blocks HTML parsing: the browser stops, downloads, and runs the script before continuing. `async` downloads the script in parallel and runs it as soon as it arrives, which may be before parsing is done and in any order relative to other scripts. `defer` also downloads in parallel but runs scripts only after the HTML is fully parsed, in the order they appear, just before `DOMContentLoaded`. Use `defer` for app scripts that depend on the DOM or on each other, and `async` for independent scripts like analytics. Scripts with `type="module"` are deferred by default.
**Example:**
```html
<script src="analytics.js" async></script>
<script src="vendor.js" defer></script>
<script src="app.js" defer></script> <!-- runs after vendor.js -->
```
**Common mistake:** Using `async` for scripts that depend on each other, which leads to random "undefined" errors depending on download speed.

### 20. What is the difference between cookies, localStorage, and sessionStorage?
**Answer:** All three store small amounts of data in the browser, scoped to an origin. Cookies are sent to the server automatically with every matching request, are limited to about 4 KB, and can be made `HttpOnly` (hidden from JavaScript), `Secure`, and `SameSite`. `localStorage` holds a few MB per origin, is only accessible from JavaScript, and lasts until it is cleared. `sessionStorage` has the same API but is tied to one browser tab and is cleared when that tab closes. Use cookies for session identifiers the server needs, and web storage for non-sensitive client preferences.
**Example:**
```js
localStorage.setItem("theme", "dark");      // survives restarts
sessionStorage.setItem("step", "2");        // only this tab
// Set by the server for auth:
// Set-Cookie: sid=abc123; HttpOnly; Secure; SameSite=Lax; Path=/
```
**Common mistake:** Storing auth tokens in `localStorage` without considering that any XSS script can read them.

## CSS
### 21. Explain the CSS box model and the `box-sizing` property.
**Answer:** Every element is a box made of four layers from inside out: content, padding, border, and margin. With the default `box-sizing: content-box`, the `width` you set applies only to the content, so padding and border are added on top and the element ends up wider than expected. With `box-sizing: border-box`, the `width` includes content, padding, and border, which makes layouts much easier to reason about. Most projects (and Tailwind's base styles) set `border-box` on all elements. Margins are outside the box and are never included in the width; vertical margins between blocks can also collapse.
**Example:**
```css
.card {
  width: 200px;
  padding: 20px;
  border: 5px solid;
}
/* content-box: total width = 200 + 40 + 10 = 250px */
/* border-box:  total width = 200px */
*, *::before, *::after { box-sizing: border-box; }
```
**Common mistake:** Forgetting margin collapsing, where the top and bottom margins of adjacent blocks merge into the larger one instead of adding up.

### 22. How does CSS specificity work?
**Answer:** When several rules target the same element and property, the browser picks a winner using the cascade: origin and importance first (including `!important` and cascade layers), then specificity, then source order. Specificity is counted as three columns (A, B, C): A is the number of ID selectors, B is classes, attributes, and pseudo-classes, and C is element types and pseudo-elements. Compare column by column from the left; one ID beats any number of classes. Inline styles beat all selectors, and `!important` overrides normal declarations. `:where()` adds zero specificity, while `:is()` and `:not()` take the specificity of their most specific argument.
**Example:**
```css
#nav a          { color: red; }   /* (1,0,1) wins */
.menu .link:hover { color: blue; } /* (0,3,0) */
a               { color: green; } /* (0,0,1) */
```
**Common mistake:** Fixing conflicts by adding `!important` everywhere instead of lowering specificity or using cascade layers.

### 23. When would you use Flexbox and when would you use CSS Grid?
**Answer:** Flexbox is a one-dimensional layout system: it arranges items along a single row or column and is great for distributing space and aligning items, such as navbars, toolbars, and centering. Grid is two-dimensional: it controls rows and columns at the same time, which fits page layouts, card galleries, and dashboards. A simple rule is that Flexbox works from the content out (items decide their size), while Grid works from the layout in (you define tracks and place items into them). They work well together, for example a Grid page layout with Flexbox inside each card.
**Example:**
```css
.toolbar { display: flex; justify-content: space-between; align-items: center; gap: 8px; }

.gallery {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 16px;
}
```
**Common mistake:** Building a two-dimensional grid with Flexbox and fighting with uneven last rows, when Grid solves it in one line.

### 24. Explain the CSS `position` values: static, relative, absolute, fixed, and sticky.
**Answer:** `static` is the default; the element follows normal flow and `top`/`left` have no effect. `relative` keeps the element's space in the flow but lets you shift it visually, and it becomes the containing block for absolute children. `absolute` removes the element from the flow and positions it relative to the nearest positioned ancestor (any value other than static), or the initial containing block if there is none. `fixed` positions relative to the viewport and stays in place when scrolling (unless an ancestor has a `transform`). `sticky` acts like relative until a scroll threshold is reached, then sticks like fixed within its parent.
**Example:**
```css
.card { position: relative; }
.card .badge { position: absolute; top: 8px; right: 8px; }
.table-header { position: sticky; top: 0; }
```
**Common mistake:** Using `position: sticky` inside a parent with `overflow: hidden` or without setting `top`, and then wondering why it does not stick.

## Tailwind CSS
### 25. What is utility-first CSS, and what are the pros and cons of Tailwind?
**Answer:** Utility-first CSS means styling elements by combining small single-purpose classes such as `flex`, `p-4`, and `text-gray-700` directly in your markup instead of writing custom class names and separate CSS. Pros: you rarely leave your HTML, you get a consistent design scale for spacing and colors, styles are local so deleting markup deletes its styles, and the final CSS only contains classes you used. Cons: markup can get long and hard to read, there is a learning curve for class names, and teams need components to avoid repeating long class lists. The usual fix for repetition is to extract a React component, not to write lots of `@apply`.
**Example:**
```html
<button class="rounded-lg bg-blue-600 px-4 py-2 font-medium text-white hover:bg-blue-700 disabled:opacity-50">
  Save
</button>
```
**Common mistake:** Saying Tailwind is "the same as inline styles"; unlike inline styles, it supports a design scale, hover/focus states, media queries, and dark mode.

### 26. What changed in Tailwind CSS v4 compared with v3?
**Answer:** Tailwind v4 moved to a CSS-first setup. Instead of `@tailwind base; @tailwind components; @tailwind utilities;` you write a single `@import "tailwindcss";`. Theme customization lives in CSS with the `@theme` directive, which defines design tokens as CSS variables that also generate utilities, so a `tailwind.config.js` file is no longer required. Content scanning is automatic (it ignores files in `.gitignore`), and you add extra paths with `@source`. It ships a much faster engine, its own Vite plugin and PostCSS package (`@tailwindcss/postcss`), and uses modern CSS features such as cascade layers and `oklch` colors.
**Example:**
```css
/* app.css */
@import "tailwindcss";

@theme {
  --color-brand-500: oklch(0.62 0.19 255);
  --font-display: "Inter", sans-serif;
}
/* Now classes like bg-brand-500 and font-display work */
```
**Common mistake:** Expecting v3 config files and `@tailwind` directives to be required in a fresh v4 project.

### 27. Why can't you build Tailwind class names dynamically, like `bg-${color}-500`?
**Answer:** Tailwind generates CSS by scanning your source files as plain text for complete class names. It does not run your JavaScript, so it never sees the final string `bg-red-500` if the code only contains `bg-${color}-500`. That class is then missing from the CSS and the style silently does nothing. The fix is to keep full class names in the code, for example in a lookup object, or to use CSS variables or inline styles for truly dynamic values. If you must include classes that never appear in source, v4 lets you list them with `@source inline(...)`.
**Example:**
```jsx
// Broken
<div className={`bg-${color}-500`} />

// Works: full class names appear in the source
const colorClasses = { red: "bg-red-500", green: "bg-green-500" };
<div className={colorClasses[color]} />
```
**Common mistake:** Thinking the build is broken or the class is wrong, when the real cause is that the scanner never saw the full class name.

## Web Performance
### 28. What are Core Web Vitals and how do you improve them?
**Answer:** Core Web Vitals are Google's main user-experience metrics. LCP (Largest Contentful Paint) measures loading: the time until the largest image or text block is visible; aim for 2.5 seconds or less. INP (Interaction to Next Paint) measures responsiveness: the delay from a user interaction to the next frame; aim for 200 ms or less. INP replaced FID in 2024. CLS (Cumulative Layout Shift) measures visual stability: how much content unexpectedly moves; aim for 0.1 or less. To improve LCP, optimize and preload the hero image and reduce server time; for INP, break up long JavaScript tasks; for CLS, reserve space for images, ads, and fonts.
**Example:**
```html
<!-- LCP: load the hero image early, do not lazy-load it -->
<img src="hero.avif" width="1200" height="600" fetchpriority="high" alt="..." />
<!-- CLS: width/height let the browser reserve space before the image loads -->
```
**Common mistake:** Adding `loading="lazy"` to the main hero image, which delays the LCP element.

### 29. What is code splitting and lazy loading, and how do you do it in React?
**Answer:** Code splitting breaks your JavaScript bundle into smaller chunks so the browser only downloads code that the current page needs. Lazy loading means loading a chunk only when it is actually needed, such as when a route opens or a modal is shown. Bundlers create a split point wherever they see a dynamic `import()`. In React you use `React.lazy` with `<Suspense>` to show a fallback while the chunk loads; Next.js offers `next/dynamic` and already splits code per route. This reduces initial bundle size, which improves load time and interactivity.
**Example:**
```jsx
import { lazy, Suspense } from "react";
const Chart = lazy(() => import("./Chart"));

function Report() {
  return (
    <Suspense fallback={<p>Loading chart...</p>}>
      <Chart />
    </Suspense>
  );
}
```
**Common mistake:** Lazy loading tiny components or content that is visible right away, which adds extra requests and loading flashes with no real gain.

### 30. What is the critical rendering path, and what are render-blocking resources?
**Answer:** The critical rendering path is the set of steps the browser takes to show the first pixels: parse HTML into the DOM, parse CSS into the CSSOM, combine them into the render tree, calculate layout, then paint and composite. CSS is render-blocking because the browser will not paint until it has the CSSOM, and classic scripts in the head block parsing. To speed this up, keep critical CSS small, load non-critical CSS later, use `defer` or `async` for scripts, preload key fonts and images, and reduce the number and size of requests. Later changes to layout properties trigger reflow (layout), which is more expensive than a repaint.
**Example:**
```html
<head>
  <link rel="preload" href="/fonts/inter.woff2" as="font" type="font/woff2" crossorigin />
  <link rel="stylesheet" href="/critical.css" />
  <script src="/app.js" defer></script>
</head>
```
**Common mistake:** Animating `width`, `top`, or `left` instead of `transform` and `opacity`, which forces layout on every frame.
