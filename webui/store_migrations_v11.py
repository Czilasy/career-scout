# -*- coding: utf-8 -*-
"""043 迁移薄壳：重建 SQL 与预检在 webui/liepin/migration.py（054）。"""

from __future__ import annotations

from webui.store_helpers import _now
from webui.platform_migrations import run_platform_migration


class StoreMigrationsV11Mixin:
    """Schema migration 043: allow the liepin platform in Flow/Track tables."""

    def _migration_043(self):
        """Rebuild flows/flow_tracks with widened CHECK constraints (idempotent)."""
        with self._connection() as conn:
            conn.execute("PRAGMA foreign_keys = OFF")
            try:
                conn.execute("BEGIN")
                if run_platform_migration(43, conn):
                    conn.execute(
                        "INSERT OR IGNORE INTO schema_migrations "
                        "(version, applied_at, description) "
                        "VALUES (43, ?, 'liepin platform in flow tables')",
                        (_now(),),
                    )
                # 树枝缺失时迁移登记表查不到版本号，保持可启动。
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.execute("PRAGMA foreign_keys = ON")
