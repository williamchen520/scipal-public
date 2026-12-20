"""Review task constants/helpers and PostgreSQL task manager instance.

The SQLite TaskManager was retired with the PG-only migration. Call sites keep
importing ``task_manager``; the object is always PGTaskManager now.
"""

from __future__ import annotations

from .task_common import (
    PERSISTED_TASK_TYPES,
    _SELECT_COLUMNS,
    _now,
    _row_to_task,
)

from .pg_tasks import PGTaskManager  # noqa: E402

task_manager = PGTaskManager()

try:
    task_manager.recover_stale_tasks()
except Exception:
    pass
