# ADR-002: PostgreSQL single-stack for retrieval and audit

- Date: 2026-11-04
- Status: accepted
- Supersedes: SQLite + Chroma mixed runtime
- Related: `docs/PostgreSQL单栈迁移计划.md`, `ARCHITECTURE.json`

## Context

The early runtime used SQLite for writes/FTS and Chroma for vectors. This made
provenance, transactions, and route-level consistency hard to reason about:
a paper, its paragraphs, its sentences, and an audit event could live in
different stores with no single query boundary.

## Decision

PostgreSQL is the runtime store for retrieval, evidence, and audit data:

```text
business tables      PostgreSQL
BM25 / full text     PostgreSQL (ParadeDB)
vector retrieval     pgvector
audit ledger         PostgreSQL
files                documents/ filesystem
```

SQLite and Chroma are archived, not part of the runtime path. The migration is
staged: verify, switch, then delete; any stage that misses its acceptance gate
stops the migration.

## Why

- One transaction boundary for paper metadata, evidence, and audit events.
- Joins between paper / paragraph / sentence / claim are natural.
- pgvector and PostgreSQL FTS remove the need to keep two indexes consistent.
- Audit queries can use the same connection and backup policy as the data.

## Consequences

- PostgreSQL becomes a hard operational dependency.
- Migrations and indexes are production concerns.
- SQLite-era tests and compatibility paths must be removed or isolated.
- The contract must reject SQLite as a default runtime path.

## Rejected alternatives

```text
SQLite + Chroma dual-write
  rejected: consistency and provenance cost
PostgreSQL + separate vector database
  rejected: another consistency boundary for little gain
```
