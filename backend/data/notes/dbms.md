# DBMS: Interview Notes

## Keys
- **Primary key**: uniquely identifies each row; only one per table; cannot be NULL.
- **Candidate key**: any minimal set of columns that could be the primary key.
- **Unique key**: enforces uniqueness; a table can have many; usually allows NULL.
- **Foreign key**: references a key in another table and enforces referential integrity, with actions such as ON DELETE CASCADE or RESTRICT.
- **Composite key**: a key made of more than one column, such as (student_id, course_id) in an enrollment table.

## Normalization
Normalization reduces redundancy and prevents insert, update and delete anomalies.
- **1NF**: each column holds atomic values; no repeating groups.
- **2NF**: 1NF and no partial dependency of a non-key column on part of a composite key.
- **3NF**: 2NF and no transitive dependency (non-key columns depend only on the key).
- **BCNF**: for every functional dependency X -> Y, X is a superkey. It is stricter than 3NF.
- **Denormalization** deliberately adds redundancy to speed up reads, at the cost of more complex writes.

## Transactions and ACID
- **Atomicity**: all or nothing; implemented with undo logs or rollback.
- **Consistency**: constraints hold before and after the transaction.
- **Isolation**: concurrent transactions do not see each other's intermediate state.
- **Durability**: committed changes survive crashes; usually implemented with a write-ahead log (WAL) flushed to disk before commit.

## Isolation levels and anomalies
| Level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| Read Uncommitted | possible | possible | possible |
| Read Committed | prevented | possible | possible |
| Repeatable Read | prevented | prevented | possible (per standard) |
| Serializable | prevented | prevented | prevented |

Many databases use **MVCC** (multi-version concurrency control): readers see a snapshot and do not block writers. PostgreSQL defaults to Read Committed; MySQL InnoDB defaults to Repeatable Read. **Write skew** is an anomaly that snapshot isolation allows and only Serializable prevents.

## Indexing
- A **B-tree** index keeps keys sorted and supports equality and range queries in O(log n).
- A **hash** index supports only equality lookups.
- A **clustered** index determines the physical order of rows; a table has at most one. Non-clustered indexes store pointers to rows.
- A **composite index** on (a, b) helps queries filtering on a, or on a and b, but generally not on b alone (the leftmost prefix rule).
- Indexes speed up reads but slow down writes and use storage. Use EXPLAIN to see whether a query uses an index.

## Joins
- **INNER JOIN** returns only matching rows.
- **LEFT JOIN** returns all rows from the left table, with NULLs where the right side does not match.
- **FULL OUTER JOIN** returns all rows from both tables.
- **CROSS JOIN** returns the Cartesian product.
- Join algorithms include nested loop, hash join and merge join; the query planner picks one based on table sizes and indexes.
