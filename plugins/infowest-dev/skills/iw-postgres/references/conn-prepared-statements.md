---
title: Use Prepared Statements Correctly with Pooling
impact: HIGH
impactDescription: Avoid prepared statement conflicts in pooled environments
tags: prepared-statements, connection-pooling, transaction-mode
---

## Use Prepared Statements Correctly with Pooling

Prepared statements are tied to individual database connections. In transaction-mode pooling, connections are shared, causing conflicts.

**Incorrect (named prepared statements with transaction pooling):**

```sql
-- Named prepared statement
prepare get_user as select * from users where id = $1;

-- In transaction mode pooling, next request may get different connection
execute get_user(123);
-- ERROR: prepared statement "get_user" does not exist
```

**Correct (use unnamed statements or session mode):**

```sql
-- Option 1: Use unnamed prepared statements (most ORMs do this automatically)
-- The query is prepared and executed in a single protocol message

-- Option 2: PgBouncer 1.21+ with max_prepared_statements > 0 (e.g. 100)
-- PgBouncer tracks protocol-level named prepared statements and re-prepares
-- them on whichever backend serves the next transaction. SQL-level
-- PREPARE/EXECUTE/DEALLOCATE are NOT tracked; use the driver's protocol-level API.

-- Option 3: Use session mode pooling (PgBouncer pool_mode = session)
-- Connection is held for entire session, prepared statements persist
```

Do not "fix" the error by wrapping `prepare`/`execute`/`deallocate` as separate autocommit statements: each can land on a different backend, which is the same failure. If you must use SQL-level `prepare`, run all three inside one `begin ... commit`.

Check your driver settings:

```sql
-- Many drivers use prepared statements by default
-- postgres.js (npm `postgres`): { prepare: false } to disable
-- node-postgres (`pg`): prepares only queries given a `name`; leave `name` unset
-- JDBC: prepareThreshold=0 to disable
```

Reference: [PREPARE](https://www.postgresql.org/docs/current/sql-prepare.html)
