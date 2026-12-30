# -*- coding: utf-8 -*-
"""041 迁移薄壳：表重建 SQL 与预检在 webui/zhitong_migration.py（051）。"""

from __future__ import annotations

from webui.store_helpers import _now
from webui.zhitong_migration import rebuild_flow_tables


class StoreMigrationsV9Mixin:
    """Schema migration 041: allow the zhitong platform in Flow/Track tables."""

    def _migration_041(self):
        """Rebuild flows/flow_tracks with widened CHECK constraints (idempotent)."""
        with self._connection() as conn:
            conn.execute("PRAGMA foreign_keys = OFF")
            try:
                conn.execute("BEGIN")
                rebuild_flow_tables(conn)
                conn.execute(
                    "INSERT OR IGNORE INTO schema_migrations "
                    "(version, applied_at, description) "
                    "VALUES (41, ?, 'zhitong platform in flow tables')",
                    (_now(),),
                )
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.execute("PRAGMA foreign_keys = ON")
