# Section Definitions

This file defines the rule categories for InfoWest Postgres best practices. Rules are assigned to sections based on their filename prefix.

---

## 1. Query Performance (query)
**Impact:** CRITICAL
**Description:** Slow queries, missing indexes, inefficient query plans. The most common source of Postgres performance issues.

## 2. Connection Management (conn)
**Impact:** CRITICAL
**Description:** PgBouncer pooling modes, connection limits, idle timeouts, prepared-statement compatibility.

## 3. Security & RLS (security)
**Impact:** CRITICAL
**Description:** Row-Level Security policies, role and privilege management for self-hosted Postgres.

## 4. Schema Design (schema)
**Impact:** HIGH
**Description:** Table design, index strategies, partitioning, and data type selection. Foundation for long-term performance.

## 5. Operations (ops)
**Impact:** HIGH
**Description:** Streaming and logical replication, backups and PITR, major-version upgrades, and server configuration tuning for self-hosted deployments.

## 6. Concurrency & Locking (lock)
**Impact:** MEDIUM-HIGH
**Description:** Transaction management, isolation levels, deadlock prevention, and lock contention patterns.

## 7. Data Access Patterns (data)
**Impact:** MEDIUM
**Description:** N+1 query elimination, batch operations, keyset pagination, and efficient data fetching.

## 8. Monitoring & Diagnostics (monitor)
**Impact:** LOW-MEDIUM
**Description:** Using pg_stat_statements, EXPLAIN ANALYZE, metrics collection, and performance diagnostics.

## 9. Advanced Features (advanced)
**Impact:** LOW
**Description:** Full-text search, JSONB optimization, PostGIS/spatial indexing, and extensions.
