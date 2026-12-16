# Backend: Top 30 Interview Questions

## Node.js
### 1. What is the Node.js event loop and how does it work?
**Answer:** Node.js runs your JavaScript on a single main thread, and the event loop is what lets it handle many tasks without blocking. Slow operations such as network and file I/O are handed off to the operating system or libuv's thread pool, and their callbacks are queued when they finish. The event loop cycles through phases: timers (`setTimeout`, `setInterval`), pending callbacks, poll (I/O events), check (`setImmediate`), and close callbacks. Between each callback, Node empties the microtask queues: first `process.nextTick` callbacks, then resolved promise callbacks. As long as no callback blocks the thread for long, one process can serve thousands of connections.
**Example:**
```js
console.log("1 sync");
setTimeout(() => console.log("5 timeout"), 0);
setImmediate(() => console.log("6 immediate"));
Promise.resolve().then(() => console.log("4 promise"));
process.nextTick(() => console.log("3 nextTick"));
console.log("2 sync");
// 1, 2, 3, 4, then 5/6 (timeout vs immediate order can vary in the main module)
```
**Common mistake:** Saying Node.js is fully single-threaded; your JS runs on one thread, but libuv uses a thread pool for things like file system, DNS lookup, crypto, and zlib.

### 2. How does Node.js handle CPU-heavy work, and what are worker threads?
**Answer:** Because JavaScript runs on one main thread, a CPU-heavy task like image processing or a big loop blocks the event loop, and every other request waits. Options are to break the work into smaller chunks, move it to a `worker_threads` Worker that runs JS on a separate thread, or send it to a background job queue (such as BullMQ) processed by other processes. The `cluster` module (or a process manager / container replicas) runs several Node processes to use all CPU cores, but it does not stop one heavy request from blocking its own process. Workers can share memory with `SharedArrayBuffer` and talk through messages.
**Example:**
```js
// main.js
import { Worker } from "node:worker_threads";
const worker = new Worker(new URL("./hash-worker.js", import.meta.url), { workerData: bigInput });
worker.on("message", (result) => console.log("done", result));

// hash-worker.js
import { parentPort, workerData } from "node:worker_threads";
parentPort.postMessage(expensiveHash(workerData));
```
**Common mistake:** Using `async`/`await` around CPU-bound code and expecting it to stop blocking; `async` does not move work to another thread.

### 3. What are streams in Node.js and what is backpressure?
**Answer:** Streams let you process data piece by piece instead of loading it all into memory. There are four types: Readable (source, like a file read), Writable (destination, like an HTTP response), Duplex (both, like a TCP socket), and Transform (changes data as it passes, like gzip). Backpressure happens when the writer is slower than the reader; `write()` returns `false` when the internal buffer is full and you should wait for the `drain` event. `stream.pipeline()` connects streams, handles backpressure, and cleans up and reports errors correctly. Streams are ideal for large files, uploads, and proxying.
**Example:**
```js
import { createReadStream, createWriteStream } from "node:fs";
import { createGzip } from "node:zlib";
import { pipeline } from "node:stream/promises";

await pipeline(
  createReadStream("big.log"),
  createGzip(),
  createWriteStream("big.log.gz")
);
```
**Common mistake:** Using `readFile` on a multi-GB file, or chaining `.pipe()` without error handling, which can leak file handles when one stream fails.

### 4. What is the difference between CommonJS and ES Modules in Node.js?
**Answer:** CommonJS (CJS) uses `require()` and `module.exports`; it loads modules synchronously at runtime and was Node's original system. ES Modules (ESM) use `import` and `export`, are the JavaScript standard, are parsed statically (which enables tree-shaking), and support top-level `await`. Node treats `.mjs` files, or `.js` files in a package with `"type": "module"`, as ESM, and `.cjs` as CommonJS. ESM can import CJS modules, and in modern Node (22.12+ and later releases) `require()` can load ESM modules as long as they do not use top-level `await`. In ESM there is no `__dirname`; use `import.meta.dirname` or `import.meta.url`.
**Example:**
```js
// CommonJS
const express = require("express");
module.exports = { start };

// ES Modules (package.json: { "type": "module" })
import express from "express";
export function start() {}
```
**Common mistake:** Mixing `require` and `import` in the same file and assuming it will work without checking the module type.

### 5. How should you handle errors in Node.js, including async errors?
**Answer:** Synchronous code and `async` functions use `try`/`catch`; promise chains use `.catch()`. Errors in event emitters are sent as an `error` event, and if nobody listens, the process crashes. Since Node 15, an unhandled promise rejection crashes the process by default, which is safer than silently ignoring it. Use `process.on("uncaughtException")` and `process.on("unhandledRejection")` only to log and shut down cleanly, not to keep running in an unknown state. Separate expected operational errors (bad input, missing record) from programmer bugs, and return proper responses for the first kind.
**Example:**
```js
async function getUser(id) {
  try {
    return await db.users.findById(id);
  } catch (err) {
    throw new Error(`Failed to load user ${id}`, { cause: err });
  }
}

process.on("unhandledRejection", (reason) => {
  logger.fatal({ reason }, "Unhandled rejection");
  process.exit(1);
});
```
**Common mistake:** Calling an async function without `await` or `.catch()`, so its error escapes every `try`/`catch`.

## Express
### 6. What is middleware in Express, and how does `next()` work?
**Answer:** Middleware is a function with the signature `(req, res, next)` that runs during the request-response cycle. Express runs middleware in the order you register it with `app.use()` or on routes. Each middleware can read or change `req` and `res`, end the request by sending a response, or call `next()` to pass control to the next function. Calling `next(err)` skips normal middleware and jumps to error-handling middleware. Common uses are parsing bodies (`express.json()`), logging, authentication, CORS, and rate limiting.
**Example:**
```js
const app = express();
app.use(express.json());

app.use((req, res, next) => {
  const start = Date.now();
  res.on("finish", () => console.log(req.method, req.url, Date.now() - start, "ms"));
  next();
});

app.get("/health", (req, res) => res.json({ ok: true }));
```
**Common mistake:** Forgetting to call `next()` or send a response, which leaves the request hanging until it times out.

### 7. How do you handle errors in Express, especially in async route handlers?
**Answer:** Express has special error-handling middleware with four parameters `(err, req, res, next)`, registered after all routes. You reach it by calling `next(err)` or by throwing in a synchronous handler. In Express 5, if an async handler returns a rejected promise or throws, Express automatically passes the error to `next`. In Express 4 you had to wrap async handlers or use a helper library, otherwise the error became an unhandled rejection. The error handler should log the error, choose a status code, and return a safe message without leaking stack traces in production.
**Example:**
```js
app.get("/users/:id", async (req, res) => {
  const user = await User.findById(req.params.id); // Express 5 forwards rejections
  if (!user) return res.status(404).json({ error: "User not found" });
  res.json(user);
});

app.use((err, req, res, next) => {
  console.error(err);
  res.status(err.status ?? 500).json({ error: "Internal server error" });
});
```
**Common mistake:** Writing the error handler with only three parameters; Express identifies error middleware by its four-argument signature.

### 8. What is `express.Router`, and how do you structure a larger Express app?
**Answer:** `express.Router()` creates a mini-app that has its own routes and middleware, which you mount on a path with `app.use("/users", usersRouter)`. This lets you split routes by feature into separate files. A common structure separates routes (URL to handler), controllers (handle request and response), services (business logic), and data access (database queries). Keeping business logic out of route handlers makes it easier to test and reuse. Shared concerns like validation and auth are applied as middleware on the router or on specific routes.
**Example:**
```js
// routes/users.js
const router = express.Router();
router.use(requireAuth);
router.get("/", listUsers);
router.get("/:id", getUser);
export default router;

// app.js
app.use("/api/users", usersRouter);
```
**Common mistake:** Putting database queries, validation, and response formatting all inside one huge route handler file.

### 9. How do you secure an Express API?
**Answer:** Start with input validation on every request using a schema library such as Zod or Joi, and use parameterized queries or an ORM to prevent SQL injection. Add `helmet` to set secure HTTP headers and configure `cors` to allow only trusted origins rather than `*` when cookies are used. Apply rate limiting (for example `express-rate-limit`) to protect login and public endpoints. Limit request body size, hide stack traces in production, and keep dependencies updated. Always use HTTPS, and store secrets in environment variables or a secret manager, never in code.
**Example:**
```js
import helmet from "helmet";
import cors from "cors";
import rateLimit from "express-rate-limit";

app.use(helmet());
app.use(cors({ origin: ["https://app.example.com"], credentials: true }));
app.use(express.json({ limit: "100kb" }));
app.use("/auth", rateLimit({ windowMs: 15 * 60 * 1000, limit: 20 }));
```
**Common mistake:** Using `cors()` with all origins allowed plus cookie credentials, assuming CORS is a security layer against attackers rather than a browser read policy.

## FastAPI
### 10. When should you use `async def` vs `def` for FastAPI endpoints?
**Answer:** FastAPI supports both. An `async def` endpoint runs directly on the event loop, so it should only use non-blocking libraries that you `await`, such as `httpx.AsyncClient` or an async database driver. A plain `def` endpoint is run in a thread pool, so blocking code like `requests` or a sync database driver will not freeze the server. The dangerous case is calling blocking code inside `async def`: it blocks the whole event loop and every other request waits. If you must call blocking code from async code, use `run_in_threadpool` or `asyncio.to_thread`.
**Example:**
```python
@app.get("/slow-sync")
def slow_sync():
    return requests.get("https://api.example.com").json()  # OK: runs in thread pool

@app.get("/fast-async")
async def fast_async():
    async with httpx.AsyncClient() as client:
        r = await client.get("https://api.example.com")
    return r.json()

@app.get("/bad")
async def bad():
    time.sleep(2)  # Blocks the event loop for everyone
```
**Common mistake:** Marking every endpoint `async def` "for speed" while still using blocking libraries inside.

### 11. How does FastAPI use Pydantic v2 for validation and serialization?
**Answer:** You declare request bodies as Pydantic `BaseModel` classes with type hints, and FastAPI validates incoming JSON against them automatically. If data is invalid, FastAPI returns a 422 response with details about each field error. `Field` adds constraints like `min_length` or `gt`, and `@field_validator` or `@model_validator` add custom checks. The `response_model` (or return type annotation) filters and serializes the output, so fields not in the model, such as a password hash, are not returned. Pydantic v2 has a Rust core and uses methods like `model_validate`, `model_dump`, and `model_config = ConfigDict(from_attributes=True)` instead of the v1 `parse_obj`, `dict()`, and `orm_mode`.
**Example:**
```python
from pydantic import BaseModel, ConfigDict, EmailStr, Field

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)

class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr

@app.post("/users", response_model=UserOut, status_code=201)
async def create_user(data: UserCreate):
    return await save_user(data)
```
**Common mistake:** Using one model for both input and output, which can accidentally expose internal fields like `hashed_password`.

### 12. What is dependency injection in FastAPI and how does `Depends` work?
**Answer:** `Depends` lets an endpoint declare things it needs, such as a database session, the current user, or settings, and FastAPI creates and passes them in for each request. Dependencies can depend on other dependencies, forming a tree, and results are cached within one request by default. A dependency written with `yield` runs setup code before the request and cleanup code after, which is perfect for opening and closing a DB session. This keeps endpoints small and makes testing easy because you can replace dependencies with `app.dependency_overrides`.
**Example:**
```python
from typing import Annotated
from fastapi import Depends

async def get_db():
    async with SessionLocal() as session:
        yield session  # closed after the response

async def get_current_user(token: str = Depends(oauth2_scheme),
                           db: AsyncSession = Depends(get_db)):
    return await verify_token_and_load_user(token, db)

CurrentUser = Annotated[User, Depends(get_current_user)]

@app.get("/me")
async def me(user: CurrentUser):
    return user
```
**Common mistake:** Creating a global DB session shared by all requests instead of one session per request through a dependency.

### 13. Why is FastAPI fast, and what does it give you out of the box?
**Answer:** FastAPI is built on Starlette, a lightweight ASGI framework, and runs on an ASGI server such as Uvicorn, so it handles many concurrent I/O-bound requests with `async`/`await`. Validation and serialization use Pydantic v2, whose core is written in Rust. "Fast" also means fast to develop: from type hints it gives automatic validation, editor autocompletion, and an OpenAPI schema. You get interactive docs at `/docs` (Swagger UI) and `/redoc` for free. It also includes dependency injection, security helpers for OAuth2 and API keys, and background tasks.
**Example:**
```python
from fastapi import FastAPI

app = FastAPI()

@app.get("/items/{item_id}")
async def read_item(item_id: int, q: str | None = None):
    return {"item_id": item_id, "q": q}
# Run: fastapi dev main.py   ->  docs at http://127.0.0.1:8000/docs
```
**Common mistake:** Claiming FastAPI makes CPU-bound Python code faster; async only helps when the app is waiting on I/O.

## Django
### 14. Explain Django's MVT architecture and the request lifecycle.
**Answer:** Django follows Model-View-Template. The Model defines data and maps to database tables through the ORM. The View is a Python function or class that receives a request, runs logic, and returns a response. The Template renders HTML with data from the view. A request first passes through the middleware stack, then the URL dispatcher (`urls.py`) finds the matching view, the view uses models and templates to build a response, and the response goes back out through middleware. Django's "view" is closer to a controller in MVC, and the template is the MVC view.
**Example:**
```python
# urls.py
urlpatterns = [path("posts/<int:pk>/", views.post_detail, name="post-detail")]

# views.py
def post_detail(request, pk):
    post = get_object_or_404(Post, pk=pk)
    return render(request, "blog/post_detail.html", {"post": post})
```
**Common mistake:** Mapping Django's "view" directly to the MVC "view" and getting confused about where business logic belongs.

### 15. What is the N+1 query problem in the Django ORM, and how do `select_related` and `prefetch_related` fix it?
**Answer:** N+1 happens when you load a list of N objects with one query and then access a related object on each one, triggering one extra query per item. For 100 books that is 101 queries. `select_related` fixes this for foreign keys and one-to-one relations by using a SQL JOIN, so everything comes back in one query. `prefetch_related` is for many-to-many and reverse foreign keys; it runs one extra query per relation and joins the results in Python. You can detect N+1 with Django Debug Toolbar, query logging, or `assertNumQueries` in tests.
**Example:**
```python
# N+1: one query for books, then one per book for author
for book in Book.objects.all():
    print(book.author.name)

# Fixed: 1 query with JOIN
for book in Book.objects.select_related("author"):
    print(book.author.name)

# Many-to-many: 2 queries total
for book in Book.objects.prefetch_related("tags"):
    print([t.name for t in book.tags.all()])
```
**Common mistake:** Using `select_related` on a many-to-many field (it does not work there), or filtering a prefetched relation with `.filter()`, which runs new queries and ignores the prefetch.

### 16. What are Django migrations and how should you work with them?
**Answer:** Migrations are versioned Python files that describe changes to your database schema, such as adding a table or column. `python manage.py makemigrations` compares your models with the last migration state and generates a new file, and `python manage.py migrate` applies pending migrations to the database. Django records applied migrations in the `django_migrations` table. Migration files should be committed to version control so every environment gets the same schema. For data changes you can write data migrations with `RunPython`.
**Example:**
```bash
python manage.py makemigrations blog
python manage.py sqlmigrate blog 0002   # preview SQL
python manage.py migrate
python manage.py showmigrations
```
**Common mistake:** Editing or deleting migrations that have already been applied in production, which leaves environments out of sync.

### 17. What are Django REST Framework serializers and viewsets?
**Answer:** Django REST Framework (DRF) is the most common toolkit for building APIs with Django. A serializer converts model instances to JSON-ready data and also validates incoming data before saving, similar to a Django form. `ModelSerializer` generates fields from a model automatically. A `ViewSet` groups the list, retrieve, create, update, and delete actions for a resource into one class, and a Router creates the URLs. DRF also provides authentication, permissions, throttling, pagination, and a browsable API.
**Example:**
```python
class PostSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ["id", "title", "body", "author"]
        read_only_fields = ["author"]

class PostViewSet(viewsets.ModelViewSet):
    queryset = Post.objects.select_related("author")
    serializer_class = PostSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

router = DefaultRouter()
router.register("posts", PostViewSet)
```
**Common mistake:** Using `fields = "__all__"` on models with sensitive fields, which exposes them in the API.

## Next.js API Routes
### 18. What are Route Handlers in the Next.js App Router, and how do they differ from Pages Router API routes?
**Answer:** Route Handlers are files named `route.ts` inside the `app` directory that export functions named after HTTP methods, such as `GET`, `POST`, `PUT`, and `DELETE`. They use the standard Web `Request` and `Response` APIs, with Next.js helpers `NextRequest` and `NextResponse`. In the old Pages Router, API routes lived in `pages/api/*` and used a single default-exported `(req, res)` handler in a Node-style API. A `route.ts` file cannot sit in the same folder as a `page.tsx`. Since Next.js 15, `GET` handlers are not cached by default.
**Example:**
```ts
// app/api/posts/route.ts
import { NextResponse } from "next/server";

export async function GET() {
  const posts = await db.post.findMany();
  return NextResponse.json(posts);
}

export async function POST(request: Request) {
  const body = await request.json();
  const post = await db.post.create({ data: body });
  return NextResponse.json(post, { status: 201 });
}
```
**Common mistake:** Trying to use `res.status().json()` from the Pages API style inside an App Router Route Handler.

### 19. When should you use a Route Handler vs a Server Action?
**Answer:** Server Actions are best for mutations triggered from your own Next.js UI, such as form submits, because they integrate with forms, pending states, and cache revalidation with little code. Route Handlers are better when you need a real HTTP endpoint with a stable URL: for webhooks from services like Stripe, for mobile apps or third-party clients, for public APIs, for non-POST methods, or for returning files and streams. Server Actions always use POST and are meant to be called from your app, not as a public API contract. Both run on the server and both need authentication and input validation.
**Example:**
```text
"Save profile" form in the app        -> Server Action
Stripe webhook                        -> app/api/webhooks/stripe/route.ts
Mobile app fetching /api/products     -> Route Handler (GET)
Download a generated CSV              -> Route Handler returning a Response
```
**Common mistake:** Building Route Handlers for every form in the app and then calling them with `fetch` from Client Components, when a Server Action would be simpler.

### 20. What is Next.js middleware (called proxy in Next.js 16), and what is it good for?
**Answer:** Next.js lets you define a function in a root file that runs before a request is completed, so you can rewrite, redirect, or change headers based on the request. It was historically called `middleware.ts`; Next.js 16 renamed the convention to `proxy.ts` to make its purpose clearer. A `config.matcher` limits which paths it runs on. Good uses are quick checks like redirecting users without a session cookie, locale redirects, A/B test rewrites, and adding headers. It should stay light; it is not the place for heavy database work, and it must not be your only authorization check because data access code should verify permissions too.
**Example:**
```ts
// proxy.ts (middleware.ts in Next.js 15 and earlier)
import { NextResponse, type NextRequest } from "next/server";

export function proxy(request: NextRequest) {
  if (!request.cookies.has("session")) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}

export const config = { matcher: ["/dashboard/:path*"] };
```
**Common mistake:** Relying only on middleware for auth; a 2025 vulnerability showed it could be bypassed, so always check authorization again where data is accessed.

## REST APIs
### 21. What is REST, and what makes an API RESTful?
**Answer:** REST (Representational State Transfer) is an architectural style for designing networked APIs. Resources are identified by URLs, usually plural nouns like `/users/42`, and you act on them with standard HTTP methods: GET reads, POST creates, PUT replaces, PATCH partly updates, and DELETE removes. The server is stateless, meaning each request carries all the information needed, such as an auth token. Responses use proper status codes and can be cacheable. Data is usually exchanged as JSON representations of the resource.
**Example:**
```text
GET    /users          list users
POST   /users          create a user
GET    /users/42       get user 42
PATCH  /users/42       update some fields of user 42
DELETE /users/42       delete user 42
GET    /users/42/orders  orders of user 42
```
**Common mistake:** Putting verbs in URLs like `/getUsers` or `/deleteUser?id=42` instead of using HTTP methods on resource URLs.

### 22. Which HTTP status codes should a REST API use, and what is the difference between 401 and 403?
**Answer:** Status codes are grouped: 2xx success, 3xx redirection, 4xx client errors, 5xx server errors. Common ones are 200 OK, 201 Created (with a `Location` header), 204 No Content, 400 Bad Request, 401 Unauthorized, 403 Forbidden, 404 Not Found, 409 Conflict, 422 Unprocessable Content (validation errors), 429 Too Many Requests, 500 Internal Server Error, and 503 Service Unavailable. 401 means the client is not authenticated: no credentials or invalid ones. 403 means the client is authenticated but not allowed to do this action. Some APIs return 404 instead of 403 to hide that a resource exists.
**Example:**
```http
POST /orders            -> 201 Created, Location: /orders/981
GET  /orders/981 (no token)        -> 401 Unauthorized
GET  /orders/981 (other user's)   -> 403 Forbidden
POST /orders (missing items field) -> 422 Unprocessable Content
```
**Common mistake:** Returning 200 OK with `{ "error": "..." }` in the body, which breaks clients, caches, and monitoring.

### 23. What is idempotency, which HTTP methods are idempotent, and how do idempotency keys work?
**Answer:** An operation is idempotent if doing it once or many times leaves the server in the same state. GET, HEAD, PUT, and DELETE are idempotent by definition; POST is not, and PATCH is not guaranteed to be. This matters because networks fail and clients retry: retrying a PUT is safe, but retrying a POST might create two orders or charge a card twice. To make POST safe to retry, the client sends a unique `Idempotency-Key` header; the server stores the key with the first result and returns the same result for repeats instead of processing again. Note that idempotent is about state, not the response; a second DELETE may return 404.
**Example:**
```http
POST /payments
Idempotency-Key: 7c9e6679-7425-40de-944b-e07fc1f90ae7
Content-Type: application/json

{ "amount": 5000, "currency": "usd" }
```
**Common mistake:** Confusing "safe" (no side effects, like GET) with "idempotent" (same final state); DELETE is idempotent but not safe.

### 24. How do you version a REST API?
**Answer:** Versioning lets you make breaking changes without breaking existing clients. The most common approach is a version in the URL path, like `/v1/users`, because it is visible and easy to route and cache. Other options are a custom header, or a media type in the `Accept` header, which keep URLs clean but are harder to test in a browser. Many APIs avoid frequent major versions by making only backward-compatible changes, such as adding optional fields, and versioning only on real breaking changes. When you retire a version, announce it early and signal it with `Deprecation` and `Sunset` headers.
**Example:**
```text
GET /v1/users/42            (URL versioning)
GET /users/42  + header  API-Version: 2025-06-01   (header / date-based)
GET /users/42  + Accept: application/vnd.example.v2+json
```
**Common mistake:** Changing a field's type or removing a field in the same version, assuming no client depends on it.

## Authentication
### 25. What is the difference between session-based authentication and JWT-based authentication?
**Answer:** With sessions, the server creates a session record (in memory, a database, or Redis) after login and gives the browser a random session ID in a cookie. Each request sends the cookie and the server looks up the session, so logging out or revoking access is as easy as deleting the record. With JWTs, the server signs a token that contains claims like user ID and expiry; the server verifies the signature without a lookup, which suits distributed services and mobile clients. The downside is that a JWT stays valid until it expires, so revocation needs short lifetimes, refresh tokens, or a deny list. JWT payloads are only base64url-encoded, not encrypted, so never put secrets in them.
**Example:**
```text
Session:  Cookie: sid=9f8a...      -> server looks up sessions["9f8a..."]
JWT:      Authorization: Bearer eyJhbGciOi...  -> server verifies signature + exp
JWT payload: { "sub": "42", "role": "admin", "exp": 1767225600 }
```
**Common mistake:** Saying JWTs are "more secure" than sessions; they solve a scaling problem but make logout and revocation harder.

### 26. What is OAuth 2.0, and how is it different from OpenID Connect?
**Answer:** OAuth 2.0 is an authorization framework that lets a user give an app limited access to their data on another service without sharing their password, for example letting an app read your Google Calendar. The app receives an access token with specific scopes. The recommended flow for web, mobile, and single-page apps is the Authorization Code flow with PKCE, which protects the code exchange from interception. OpenID Connect (OIDC) is a layer on top of OAuth 2.0 for authentication: it adds an ID token (a JWT) that says who the user is. "Sign in with Google" uses OIDC.
**Example:**
```text
1. App redirects user to provider /authorize?response_type=code&client_id=...&scope=openid email&code_challenge=...
2. User logs in and consents; provider redirects back with ?code=abc
3. App's backend exchanges code + code_verifier at /token
4. Receives access_token (+ id_token with OIDC, + optional refresh_token)
```
**Common mistake:** Using the old Implicit flow or treating an OAuth access token as proof of the user's identity instead of using an OIDC ID token.

### 27. How should you store user passwords?
**Answer:** Never store passwords in plain text or with reversible encryption. Store a hash created with a slow, salted password hashing algorithm: Argon2id is the current top recommendation, with bcrypt and scrypt as acceptable alternatives. A unique random salt per password stops attackers from using precomputed tables and makes identical passwords produce different hashes. Slow, tunable work factors make brute-force attacks expensive. Fast hashes like MD5 or SHA-256 alone are not suitable because GPUs can try billions per second. On login, hash the submitted password with the stored parameters and compare.
**Example:**
```python
from pwdlib import PasswordHash  # or argon2-cffi / bcrypt

password_hash = PasswordHash.recommended()  # Argon2id
hashed = password_hash.hash("s3cret-Passw0rd")
password_hash.verify("s3cret-Passw0rd", hashed)  # True
```
**Common mistake:** Using SHA-256 with a salt and calling it secure; it is far too fast for password storage.

## GraphQL
### 28. What is GraphQL and how is it different from REST?
**Answer:** GraphQL is a query language and runtime for APIs where the client asks for exactly the fields it needs from a typed schema. It usually has one endpoint (like `/graphql`), and a single query can fetch nested related data, which avoids over-fetching (too many fields) and under-fetching (many round trips) common with REST. The schema is strongly typed and introspectable, so tools can generate types and docs. Trade-offs: HTTP caching is harder because most requests are POSTs to one URL, errors often come back with status 200, and the server must protect against expensive queries. REST is simpler for straightforward resource APIs.
**Example:**
```graphql
query {
  user(id: "42") {
    name
    posts(first: 3) {
      title
      commentsCount
    }
  }
}
```
**Common mistake:** Claiming GraphQL is always faster than REST; a badly designed resolver layer can be much slower.

### 29. What is the N+1 problem in GraphQL and how does DataLoader solve it?
**Answer:** Resolvers run per field, so a query for 50 posts with their authors can run one query for the posts and then the `author` resolver once per post, giving 51 database queries. DataLoader solves this by batching and caching. Each resolver calls `loader.load(id)`, DataLoader collects all the IDs requested in the same tick of the event loop, and calls your batch function once with the full list, such as `SELECT * FROM users WHERE id IN (...)`. The batch function must return results in the same order as the keys. A new DataLoader should be created for each request so cached data does not leak between users.
**Example:**
```js
import DataLoader from "dataloader";

const createLoaders = () => ({
  userById: new DataLoader(async (ids) => {
    const users = await db.user.findMany({ where: { id: { in: ids } } });
    const map = new Map(users.map((u) => [u.id, u]));
    return ids.map((id) => map.get(id) ?? null); // same order as ids
  }),
});

const resolvers = {
  Post: { author: (post, _args, ctx) => ctx.loaders.userById.load(post.authorId) },
};
```
**Common mistake:** Creating one global DataLoader for the whole server, which serves stale data and can leak one user's data to another.

### 30. What are the schema, types, and resolvers in GraphQL, and how is a query executed?
**Answer:** The schema defines all types and the operations available: `Query` for reads, `Mutation` for writes, and `Subscription` for real-time events. Each field has a type, and `!` marks non-null fields. Resolvers are functions that return the data for a field; they receive the parent object, the arguments, a shared context (for things like the current user and DataLoaders), and info about the query. When a query arrives, the server parses it, validates it against the schema, then executes it by calling resolvers from the root down, with sibling fields resolved in parallel where possible. If a field has no resolver, the default resolver returns the property of the same name from the parent.
**Example:**
```graphql
type User { id: ID!  name: String!  posts: [Post!]! }
type Post { id: ID!  title: String!  author: User! }
type Query { user(id: ID!): User }
type Mutation { createPost(title: String!): Post! }
```
```js
const resolvers = {
  Query: { user: (_parent, { id }, ctx) => ctx.db.user.findUnique({ where: { id } }) },
  User: { posts: (user, _args, ctx) => ctx.db.post.findMany({ where: { authorId: user.id } }) },
};
```
**Common mistake:** Doing authorization only at the top-level query and forgetting that nested fields can expose data through other paths.
