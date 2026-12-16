# Databases: Top 30 Interview Questions

## PostgreSQL

### 1. What is MVCC in PostgreSQL?
**Answer:** MVCC (Multi-Version Concurrency Control) means PostgreSQL keeps several versions of a row instead of overwriting it in place. An UPDATE writes a new row version and marks the old one as expired; a DELETE only marks the row as expired. Each transaction reads from a snapshot, so it sees only the versions that were committed when its snapshot was taken. Because of this, readers do not block writers and writers do not block readers. The cost is that old, dead row versions pile up and must be cleaned up later by VACUUM.
**Example:**
```sql
-- Session A
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT balance FROM accounts WHERE id = 1;   -- returns 100

-- Session B (commits while A is still open)
UPDATE accounts SET balance = 50 WHERE id = 1;

-- Session A again
SELECT balance FROM accounts WHERE id = 1;   -- still 100: A reads its snapshot
COMMIT;
```
**Common mistake:** Saying MVCC removes all locking; writers that update the same row still wait for each other with row-level locks.

### 2. What transaction isolation levels does PostgreSQL support, and which is the default?
**Answer:** PostgreSQL accepts the four SQL standard levels: Read Uncommitted, Read Committed, Repeatable Read and Serializable. The default is Read Committed, where each statement sees data committed before that statement started. Read Uncommitted behaves exactly like Read Committed in PostgreSQL, so dirty reads never happen. Repeatable Read uses one snapshot for the whole transaction, which in PostgreSQL also prevents phantom reads. Serializable adds Serializable Snapshot Isolation (SSI), which detects dangerous patterns such as write skew and aborts one transaction with a serialization failure that the application must retry.
**Example:**
```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM doctors WHERE on_call = true;
UPDATE doctors SET on_call = false WHERE id = 7;
COMMIT;  -- may fail with SQLSTATE 40001; the app should retry the transaction
```
**Common mistake:** Using Serializable without adding retry logic for serialization failures (SQLSTATE 40001).

### 3. What is VACUUM and why does PostgreSQL need it?
**Answer:** Because of MVCC, updates and deletes leave dead row versions (dead tuples) in tables and indexes. Plain VACUUM marks that space as reusable, updates the visibility map (which helps index-only scans), and freezes old transaction IDs to prevent transaction ID wraparound. Autovacuum runs this automatically in the background and should almost never be turned off. VACUUM FULL rewrites the whole table to return space to the operating system, but it takes an exclusive lock that blocks reads and writes. ANALYZE, often run together with VACUUM, refreshes the statistics that the query planner uses.
**Example:**
```sql
-- Check which tables have many dead tuples
SELECT relname, n_dead_tup, last_autovacuum
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 5;

VACUUM (VERBOSE, ANALYZE) orders;
```
**Common mistake:** Running VACUUM FULL on a busy production table without realizing it locks the table for the whole rewrite.

### 4. What is the difference between JSON and JSONB in PostgreSQL?
**Answer:** JSON stores the input text exactly as given, including whitespace, key order and duplicate keys, so it must be re-parsed on every access. JSONB stores a parsed binary format: it removes whitespace, does not keep key order, and keeps only the last value for duplicate keys. JSONB is a little slower to insert but much faster to query, and it supports GIN indexes and containment operators such as `@>`. In practice JSONB is the right choice for almost all use cases. JSON is only useful when you must keep the exact original text.
**Example:**
```sql
CREATE TABLE events (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, data jsonb);
CREATE INDEX events_data_gin ON events USING gin (data);

SELECT id FROM events WHERE data @> '{"type": "signup"}';
SELECT data->>'email' AS email FROM events WHERE data->>'type' = 'signup';
```
**Common mistake:** Putting everything into a JSONB column instead of real columns, losing type checks, constraints and good statistics.

### 5. Why do PostgreSQL applications use a connection pooler such as PgBouncer?
**Answer:** PostgreSQL starts a separate operating system process for every client connection, and each one uses memory. Thousands of connections waste resources and can slow the server down, even if most of them are idle. A pooler like PgBouncer keeps a small number of real server connections and shares them among many client connections. In transaction pooling mode, a server connection is given to a client only for the length of one transaction, which allows very high client counts. Applications usually also have their own in-process pool, for example in SQLAlchemy or HikariCP.
**Example:**
```ini
; pgbouncer.ini (simplified)
[databases]
appdb = host=127.0.0.1 port=5432 dbname=appdb

[pgbouncer]
listen_port = 6432
pool_mode = transaction
max_client_conn = 2000
default_pool_size = 20
```
**Common mistake:** Simply raising `max_connections` to a very large number instead of pooling connections.

## SQLite

### 6. When should you use SQLite, and what are its limits?
**Answer:** SQLite is an embedded database: it is a library inside your application that stores the whole database in a single file, with no separate server to run. It is a great fit for mobile and desktop apps, tests, prototypes, edge devices, and small to medium websites that run on one server. Its main limit is that only one writer can write at a time, so very write-heavy workloads with many concurrent writers suffer. It also cannot be safely shared over a network file system and has no built-in users, roles or replication. When you need many servers writing to the same data, a client-server database like PostgreSQL is a better choice.
**Example:**
```python
import sqlite3

conn = sqlite3.connect("app.db")   # the whole database is this one file
conn.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, body TEXT)")
conn.execute("INSERT INTO notes (body) VALUES (?)", ("hello",))
conn.commit()
```
**Common mistake:** Calling SQLite a toy database; it is fully transactional (ACID) and handles a lot of read traffic very well.

### 7. What is WAL mode in SQLite and why turn it on?
**Answer:** By default SQLite uses a rollback journal, where a writer blocks readers while it commits. In WAL (write-ahead log) mode, changes are appended to a separate `-wal` file and later copied back into the main database file during a checkpoint. This lets readers keep reading while one writer writes, which greatly improves concurrency for web apps. There is still only one writer at a time. WAL mode is persistent once set on a database file, and it does not work over network file systems because it needs shared memory.
**Example:**
```sql
PRAGMA journal_mode = WAL;     -- returns 'wal'
PRAGMA synchronous = NORMAL;   -- common, safe pairing with WAL
PRAGMA busy_timeout = 5000;    -- wait up to 5s for a lock instead of failing at once
```
**Common mistake:** Thinking WAL mode allows multiple writers at the same time; it only lets readers and one writer work in parallel.

### 8. How does SQLite handle data types?
**Answer:** SQLite uses dynamic typing: a value has a type, but a column only has a type affinity, which is a preference. For example, a column declared INTEGER will try to convert the text '42' into a number, but it will still accept the text 'hello'. The storage classes are NULL, INTEGER, REAL, TEXT and BLOB. Since version 3.37, you can declare a table as STRICT, which makes SQLite reject values that do not match the column type. SQLite also has no separate date type, so dates are usually stored as ISO-8601 text or as Unix timestamps.
**Example:**
```sql
CREATE TABLE loose (n INTEGER);
INSERT INTO loose VALUES ('hello');   -- accepted

CREATE TABLE strict_t (n INTEGER) STRICT;
INSERT INTO strict_t VALUES ('hello'); -- error: cannot store TEXT value in INTEGER column
```
**Common mistake:** Assuming SQLite enforces column types like PostgreSQL does without STRICT tables.

## MongoDB

### 9. In MongoDB schema design, when do you embed documents and when do you reference them?
**Answer:** Embed related data when it is read together with the parent, belongs only to that parent, and stays bounded in size, such as the addresses of a user or the line items of an order. Embedding gives you one read and atomic updates on a single document. Use references (store an id and look it up) when the related data is large, grows without limit, is shared by many parents, or is often accessed on its own. Remember that a single document has a 16 MB size limit. The main rule is to design for your application's query patterns, not for normalization.
**Example:**
```javascript
// Embed: order items always read with the order
{ _id: 1, customer_id: 42, items: [ { sku: "A1", qty: 2 }, { sku: "B7", qty: 1 } ] }

// Reference: comments can grow without limit, so keep them in their own collection
{ _id: 900, post_id: 1, author: "sam", text: "Nice post" }
```
**Common mistake:** Embedding an array that grows without limit, such as all comments or log entries, inside a single document.

### 10. What is the MongoDB aggregation pipeline?
**Answer:** The aggregation pipeline processes documents through a sequence of stages, where the output of one stage is the input of the next. Common stages are `$match` (filter), `$group` (group and compute totals), `$project` or `$addFields` (reshape), `$sort`, `$limit`, `$lookup` (join with another collection) and `$unwind` (turn array elements into separate documents). It is MongoDB's main tool for reporting and analytics. For good performance, put `$match` and `$sort` early so they can use indexes and reduce the number of documents later stages must process.
**Example:**
```javascript
db.orders.aggregate([
  { $match: { status: "paid" } },
  { $group: { _id: "$customer_id", total: { $sum: "$amount" } } },
  { $sort: { total: -1 } },
  { $limit: 5 }
])
```
**Common mistake:** Placing `$match` after `$group` or `$lookup`, so the pipeline scans and processes far more documents than needed.

### 11. What is the difference between a replica set and sharding in MongoDB?
**Answer:** A replica set is a group of servers holding copies of the same data: one primary accepts writes and secondaries replicate from it. If the primary fails, the members hold an election and a secondary becomes the new primary, so a replica set gives high availability and data redundancy. Sharding splits data across several shards based on a shard key, so it gives horizontal scale for data size and write throughput. In production each shard is itself a replica set, and `mongos` routers send queries to the right shards. So replication is about availability, while sharding is about scale.
**Example:**
```javascript
// Replica set status
rs.status()

// Shard a collection by a hashed key
sh.shardCollection("shop.orders", { customer_id: "hashed" })
```
**Common mistake:** Thinking replication makes writes scale; all writes still go to the single primary.

### 12. Does MongoDB support transactions?
**Answer:** Yes. Every write to a single document is atomic, even when it changes several fields or embedded arrays. Since version 4.0 MongoDB supports multi-document ACID transactions on replica sets, and since 4.2 on sharded clusters. Transactions have a cost in performance and have a default time limit of 60 seconds, so a good schema design that keeps related data in one document is still preferred. You also control durability and consistency with write concern (for example `w: "majority"`) and read concern.
**Example:**
```javascript
const session = client.startSession();
await session.withTransaction(async () => {
  await accounts.updateOne({ _id: "A" }, { $inc: { balance: -100 } }, { session });
  await accounts.updateOne({ _id: "B" }, { $inc: { balance: 100 } }, { session });
});
await session.endSession();
```
**Common mistake:** Saying MongoDB has no transactions, or using multi-document transactions everywhere instead of modeling data well.

## Redis

### 13. What are the main Redis data types and their use cases?
**Answer:** Strings hold text, numbers or binary data and are used for caching and counters with INCR. Hashes store field-value pairs, good for objects such as a user profile. Lists are ordered and good for simple queues. Sets hold unique members, useful for tags or unique visitors, and Sorted Sets order members by a score, which makes them perfect for leaderboards and time-based ranking. Redis also has Streams for append-only event logs with consumer groups, plus Bitmaps, HyperLogLog for approximate counting, and geospatial indexes.
**Example:**
```bash
SET page:home:views 0
INCR page:home:views
HSET user:1 name "Asha" plan "pro"
LPUSH jobs "job-17"
ZADD leaderboard 1500 "alice" 1320 "bob"
ZREVRANGE leaderboard 0 9 WITHSCORES
```
**Common mistake:** Storing every object as one big JSON string, then rewriting the whole value to change one field instead of using a hash.

### 14. How does Redis persistence work: RDB vs AOF?
**Answer:** RDB takes point-in-time snapshots of the whole dataset at intervals, using a forked child process. It produces compact files that are good for backups and fast restarts, but you can lose the writes made since the last snapshot. AOF (append-only file) logs every write command and replays them on restart. With the common `appendfsync everysec` setting you lose at most about one second of writes. Since Redis 7, AOF is stored as a base file plus incremental files, and many setups enable both AOF and RDB together.
**Example:**
```conf
# redis.conf
save 3600 1 300 100 60 10000   # RDB snapshot rules
appendonly yes                 # enable AOF
appendfsync everysec           # fsync about once per second
```
**Common mistake:** Treating Redis as a durable primary database with persistence turned off, then losing everything on restart.

### 15. What is cache-aside, and how do you handle cache invalidation?
**Answer:** In the cache-aside pattern, the application first looks for data in Redis; on a miss it reads from the database, stores the result in Redis with a TTL, and returns it. When data changes, the usual approach is to update the database first and then delete the cache key, so the next read reloads fresh data. A TTL acts as a safety net, so stale data cannot live forever. Watch out for a cache stampede, when many requests miss at the same time and hit the database together; you can fix it with locks, request coalescing or a random jitter on the TTL.
**Example:**
```python
def get_user(user_id):
    key = f"user:{user_id}"
    cached = r.get(key)
    if cached:
        return json.loads(cached)
    user = db.fetch_user(user_id)
    r.set(key, json.dumps(user), ex=300)   # 5-minute TTL
    return user

def update_user(user_id, data):
    db.update_user(user_id, data)
    r.delete(f"user:{user_id}")            # invalidate after the DB write
```
**Common mistake:** Updating the cache before the database write succeeds, which can leave the cache with data that was never saved.

### 16. How do key expiry and eviction work in Redis?
**Answer:** Expiry is set per key with a TTL, for example `SET key value EX 60` or `EXPIRE key 60`, and Redis deletes the key once the time has passed. Eviction is different: it happens when Redis reaches its `maxmemory` limit and must remove keys to make room. The `maxmemory-policy` setting controls this, for example `allkeys-lru`, `allkeys-lfu`, `volatile-lru` (only keys with a TTL) or `noeviction`, which returns errors on writes when memory is full. For a pure cache, `allkeys-lru` or `allkeys-lfu` is a common choice.
**Example:**
```bash
SET session:abc "data" EX 1800
TTL session:abc          # seconds left
CONFIG SET maxmemory 2gb
CONFIG SET maxmemory-policy allkeys-lru
```
**Common mistake:** Confusing TTL expiry with eviction, or using a `volatile-*` policy when most keys have no TTL, so nothing can be evicted.

### 17. Why is Redis so fast, and is it single-threaded?
**Answer:** Redis keeps all data in memory and uses simple, efficient data structures, so most commands take microseconds. Commands are executed by a single main thread using an event loop, which avoids lock overhead and makes each command atomic. Since Redis 6, optional I/O threads can handle network reading and writing, but command execution is still single-threaded. Some work, such as deleting big keys with UNLINK and saving snapshots, happens in background threads or child processes. Because of the single execution thread, one slow command like `KEYS *` on a large database blocks every other client.
**Example:**
```bash
# Bad on large databases: blocks the server
KEYS user:*

# Better: iterate in small batches
SCAN 0 MATCH user:* COUNT 100
```
**Common mistake:** Running `KEYS *` or huge range queries in production, not realizing they block every other client.

## SQL Queries

### 18. Explain the different types of SQL joins.
**Answer:** An INNER JOIN returns only rows that have a match in both tables. A LEFT JOIN returns all rows from the left table, with NULLs for the right side when there is no match; RIGHT JOIN is the mirror image. A FULL OUTER JOIN returns all rows from both sides, matched where possible. A CROSS JOIN returns every combination of rows (a Cartesian product), and a self join joins a table to itself, for example to match employees with their managers.
**Example:**
```sql
-- All customers, including those with no orders
SELECT c.name, o.id AS order_id
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id;

-- Customers with no orders at all
SELECT c.name
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE o.id IS NULL;
```
**Common mistake:** Filtering the right table in the WHERE clause of a LEFT JOIN, which silently turns it into an INNER JOIN; put that condition in the ON clause instead.

### 19. What is the difference between WHERE and HAVING?
**Answer:** WHERE filters individual rows before grouping, so it cannot use aggregate functions like COUNT or SUM. GROUP BY then puts the remaining rows into groups, and HAVING filters those groups after the aggregates are computed. The logical order is FROM, WHERE, GROUP BY, HAVING, SELECT, ORDER BY. For performance, filter as much as possible in WHERE, and use HAVING only for conditions on aggregates.
**Example:**
```sql
SELECT customer_id, COUNT(*) AS orders, SUM(amount) AS total
FROM orders
WHERE status = 'paid'          -- row filter
GROUP BY customer_id
HAVING SUM(amount) > 1000      -- group filter
ORDER BY total DESC;
```
**Common mistake:** Writing `WHERE COUNT(*) > 5`, which is an error, or putting plain row filters in HAVING.

### 20. What are window functions? Explain ROW_NUMBER, RANK and DENSE_RANK.
**Answer:** A window function computes a value over a set of related rows (the window) without collapsing them into one row the way GROUP BY does. You define the window with `OVER (PARTITION BY ... ORDER BY ...)`. ROW_NUMBER gives each row a unique number, even for ties. RANK gives tied rows the same rank and then skips numbers (1, 1, 3), while DENSE_RANK gives ties the same rank without gaps (1, 1, 2). Other useful window functions are LAG and LEAD and running totals with `SUM(...) OVER (ORDER BY ...)`.
**Example:**
```sql
SELECT name, department, salary,
       ROW_NUMBER() OVER (PARTITION BY department ORDER BY salary DESC) AS rn,
       RANK()       OVER (PARTITION BY department ORDER BY salary DESC) AS rnk,
       DENSE_RANK() OVER (PARTITION BY department ORDER BY salary DESC) AS drnk
FROM employees;
```
**Common mistake:** Filtering on a window function in WHERE; you must wrap the query in a subquery or CTE first, because window functions run after WHERE.

### 21. How do you find the second highest (or Nth highest) salary?
**Answer:** A clean general approach is DENSE_RANK, which handles ties correctly: rank salaries in descending order and pick the rows where the rank equals N. Another approach for the second highest is to take the maximum salary that is lower than the overall maximum. You can also use `SELECT DISTINCT salary ... ORDER BY salary DESC LIMIT 1 OFFSET N-1`. Interviewers usually want you to mention ties and what to return when there is no Nth value.
**Example:**
```sql
-- Nth highest with ties handled (N = 2)
SELECT DISTINCT salary
FROM (
  SELECT salary, DENSE_RANK() OVER (ORDER BY salary DESC) AS r
  FROM employees
) t
WHERE r = 2;

-- Alternative for second highest
SELECT MAX(salary) FROM employees
WHERE salary < (SELECT MAX(salary) FROM employees);
```
**Common mistake:** Using `ORDER BY salary DESC LIMIT 1 OFFSET 1` without DISTINCT, which returns the top salary again when two people share it.

### 22. What is a CTE, and what is a recursive CTE used for?
**Answer:** A CTE (Common Table Expression) is a named temporary result defined with WITH at the start of a query. It makes long queries easier to read by breaking them into named steps, and you can refer to it several times. A recursive CTE refers to itself and is used to walk hierarchies or graphs, such as an org chart, category tree or folder structure. It has a base case plus a recursive part joined with UNION ALL. In PostgreSQL 12 and later, simple non-recursive CTEs are usually inlined by the planner, so they are not an optimization fence unless you write MATERIALIZED.
**Example:**
```sql
WITH RECURSIVE reports AS (
  SELECT id, name, manager_id FROM employees WHERE id = 1      -- base case
  UNION ALL
  SELECT e.id, e.name, e.manager_id
  FROM employees e
  JOIN reports r ON e.manager_id = r.id                        -- recursive step
)
SELECT * FROM reports;
```
**Common mistake:** Writing a recursive CTE with no stopping condition on cyclic data, which loops forever.

## Indexing

### 23. What is a database index, and what are its trade-offs?
**Answer:** An index is a separate data structure, usually a B-tree, that keeps column values sorted with pointers to the table rows. It lets the database find matching rows in about O(log n) steps instead of scanning the whole table. Indexes speed up WHERE filters, joins, ORDER BY and uniqueness checks. The trade-offs are extra disk space and slower INSERT, UPDATE and DELETE, because every index must also be updated. So you should index columns that real queries filter, join or sort on, not every column.
**Example:**
```sql
CREATE INDEX idx_orders_customer ON orders (customer_id);

-- PostgreSQL: build without blocking writes on a busy table
CREATE INDEX CONCURRENTLY idx_orders_created ON orders (created_at);
```
**Common mistake:** Adding an index on every column, which slows down writes and still may not help the actual queries.

### 24. What is the difference between B-tree, hash, GIN and BRIN indexes in PostgreSQL?
**Answer:** B-tree is the default and supports equality, range queries (`<`, `>`, BETWEEN), sorting and prefix LIKE. A hash index supports only equality; it is crash-safe since PostgreSQL 10 but is rarely better than a B-tree. GIN (Generalized Inverted Index) maps each element inside a value to the rows that contain it, so it is used for JSONB, arrays and full-text search. GiST supports things like geometric data and range overlap, and BRIN stores small summaries of block ranges, which works well for huge tables whose values follow the physical order, such as time-series data.
**Example:**
```sql
CREATE INDEX ON users (email);                          -- B-tree (default)
CREATE INDEX ON sessions USING hash (token);            -- equality only
CREATE INDEX ON products USING gin (tags);              -- array: tags @> ARRAY['red']
CREATE INDEX ON docs USING gin (to_tsvector('english', body));  -- full-text search
CREATE INDEX ON logs USING brin (created_at);           -- large append-only table
```
**Common mistake:** Using a B-tree index on a JSONB or array column and expecting it to speed up containment queries.

### 25. How do you choose the column order in a composite index?
**Answer:** A composite B-tree index on (a, b, c) is sorted by a first, then b, then c. It can be used for filters on a, on a and b, or on a, b and c, but generally not efficiently for a filter on b alone; this is the leftmost prefix rule. Put columns compared with equality first and range or sort columns after them, because once the index hits a range condition the following columns cannot narrow the search as well. Then, among the equality columns, consider which queries you need to serve and how selective each column is. Matching the index order to ORDER BY can also avoid a separate sort step.
**Example:**
```sql
-- Query: WHERE customer_id = ? AND created_at >= ? ORDER BY created_at
CREATE INDEX idx_orders_cust_created ON orders (customer_id, created_at);

-- Uses the index well:   WHERE customer_id = 5 AND created_at >= '2026-01-01'
-- Cannot use it well:    WHERE created_at >= '2026-01-01'   (skips the first column)
```
**Common mistake:** Always putting the most selective column first, even when it is used with a range condition and the other column is an equality filter.

### 26. How do you use EXPLAIN and EXPLAIN ANALYZE to tune a query?
**Answer:** EXPLAIN shows the plan the planner chose, such as Seq Scan, Index Scan, Bitmap Heap Scan, Nested Loop or Hash Join, along with estimated costs and row counts. EXPLAIN ANALYZE actually runs the query and adds real times and real row counts. Look for slow sequential scans on big tables, large differences between estimated and actual rows (which point to stale statistics), and expensive sorts that spill to disk. Adding BUFFERS shows how much data came from cache versus disk.
**Example:**
```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM orders WHERE customer_id = 42 ORDER BY created_at DESC LIMIT 10;

-- Then compare "rows=" estimates with "actual ... rows=" values,
-- and run ANALYZE orders; if the estimates are far off.
```
**Common mistake:** Running EXPLAIN ANALYZE on an UPDATE or DELETE in production without wrapping it in a transaction you roll back, because it really executes the statement.

### 27. Why might the database not use an index you created?
**Answer:** The planner may decide a sequential scan is cheaper, for example when the query returns a large share of the table or the table is tiny. The index may not match the query: wrapping the column in a function (`WHERE lower(email) = ...`), using a leading wildcard (`LIKE '%abc'`), or comparing with a different data type can all stop index use. A composite index may be skipped if the query does not filter on its leading column. Stale statistics can also mislead the planner, so running ANALYZE may help.
**Example:**
```sql
-- Not indexable with a plain index on email
SELECT * FROM users WHERE lower(email) = 'a@b.com';

-- Fix: an expression index that matches the query
CREATE INDEX idx_users_lower_email ON users (lower(email));
```
**Common mistake:** Assuming an index scan is always faster than a sequential scan; for queries that read most of the table it is often slower.

## ORMs

### 28. What is the N+1 query problem and how do you fix it?
**Answer:** The N+1 problem happens when code runs one query to load a list of N parent rows and then one extra query per row to load related data, giving N+1 queries in total. It often comes from lazy loading in ORMs, where accessing `post.author` inside a loop triggers a new query each time. It works fine with test data but becomes very slow in production. The fix is eager loading, which fetches the related data in one JOIN or one extra `IN (...)` query, for example `selectinload` or `joinedload` in SQLAlchemy, `select_related` or `prefetch_related` in Django, or `include` in Prisma.
**Example:**
```python
# N+1: one query for posts, then one per post for the author
posts = session.scalars(select(Post)).all()
for p in posts:
    print(p.author.name)

# Fixed: two queries in total
from sqlalchemy.orm import selectinload
posts = session.scalars(select(Post).options(selectinload(Post.author))).all()
```
**Common mistake:** Never looking at the SQL the ORM generates; turning on query logging in development quickly shows N+1 patterns.

### 29. What are database migrations and how should you manage them?
**Answer:** Migrations are versioned scripts that change the database schema step by step, such as creating tables, adding columns or adding indexes. Tools like Alembic, Django migrations, Flyway, Liquibase or Prisma Migrate keep them in version control and record which ones have been applied, so every environment ends up with the same schema. Each migration should be small, reviewed, and tested on realistic data before production. For zero-downtime deploys, make changes backward compatible, for example add a nullable column first, backfill data, and drop old columns only in a later release.
**Example:**
```bash
# Alembic
alembic revision --autogenerate -m "add phone to users"
alembic upgrade head
alembic downgrade -1
```
**Common mistake:** Editing a migration that has already run in production instead of adding a new one, or trusting autogenerate output without reviewing it.

### 30. What are the pros and cons of using an ORM versus writing raw SQL?
**Answer:** An ORM maps tables to classes, which speeds up development, reduces boilerplate, handles parameter binding (which helps prevent SQL injection), and makes it easier to switch databases. The downsides are hidden or inefficient queries such as N+1, a learning curve, and awkward support for advanced features like window functions or database-specific types. Raw SQL gives full control and the best performance for complex queries but means more manual mapping code. Most teams use an ORM for everyday CRUD and drop to raw SQL or a query builder for complex reports and hot paths.
**Example:**
```python
# ORM style (SQLAlchemy 2.0)
users = session.scalars(select(User).where(User.active.is_(True))).all()

# Raw SQL with safe parameter binding
rows = session.execute(text("SELECT id, email FROM users WHERE created_at > :d"), {"d": cutoff}).all()
```
**Common mistake:** Building raw SQL with string formatting (f-strings) instead of bound parameters, which opens the door to SQL injection.
