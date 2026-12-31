# -*- coding: utf-8 -*-
"""042 迁移薄壳：表重建 SQL 与预检在 webui/qiancheng_migration.py（052）。"""

from __future__ import annotations

from webui.store_helpers import _now
from webui.platform_migrations import run_platform_migration


class StoreMigrationsV10Mixin:
    """Schema migration 042: allow the qiancheng platform in Flow/Track tables."""

    def _migration_042(self):
        """Rebuild flows/flow_tracks with widened CHECK constraints (idempotent)."""
        with self._connection() as conn:
            conn.execute("PRAGMA foreign_keys = OFF")
            try:
                conn.execute("BEGIN")
                if run_platform_migration(42, conn):
                    conn.execute(
                        "INSERT OR IGNORE INTO schema_migrations "
                        "(version, applied_at, description) "
                        "VALUES (42, ?, 'qiancheng platform in flow tables')",
                        (_now(),),
                    )
                # 树枝缺失时跳过迁移且不落版本号，否则恢复树枝后永不重跑。
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.execute("PRAGMA foreign_keys = ON")
