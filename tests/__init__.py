import os

# Runtime tenancy defaults to PG; tests inject the SQLite fixture.
import services.tenancy.service as _tenancy_service
import tests.support.tenancy_memory as _tenancy_memory

_tenancy_service.configure(_tenancy_memory)

# Login rate limiting defaults to PostgreSQL when a DSN is configured; tests
# always use the in-process limiter unless a test injects its own store.
import services.security.login_limiter as _login_limiter
_login_limiter.configure(_login_limiter.default_memory_limiter())

from services.tenancy import pg_writes as _tenancy_writes
_tenancy_writes.audit_event = lambda *args, **kwargs: None


import services.tenancy.permissions as _tenancy_permissions


_tenancy_permissions.audit = lambda *args, **kwargs: None

import services.experiments.service as _exp_service
import services.experiments.runs as _exp_runs
import tests.support.experiments_memory as _exp_memory
import tests.support.experiments_runs_memory as _exp_runs_memory

_exp_service.configure(_exp_memory)
_exp_runs.configure(_exp_runs_memory)

import services.search.ingest_tasks as _ingest_tasks
import tests.support.ingest_tasks_memory as _ingest_tasks_memory

_ingest_tasks.configure(lambda db_path: _ingest_tasks_memory.MemoryTaskStore(db_path))

import services.search.ingest_writer as _ingest_writer
import tests.support.ingest_memory_writer as _ingest_writer_memory

_ingest_writer.configure(lambda db_path: _ingest_writer_memory.MemoryIngestWriter(db_path))
