# -*- coding: utf-8 -*-
"""041 迁移薄壳：表重建 SQL 由平台迁移登记表懒加载（051）。"""

from __future__ import annotations

from webui.store_helpers import _now
from webui.platform_migrations import run_platform_migration


class StoreMigrationsV9Mixin:
    """Schema migration 041: allow the zhitong platform in Flow/Track tables."""

    def _migration_041(self):
        """Rebuild flows/flow_tracks with widened CHECK constraints (idempotent)."""
        with self._connection() as conn:
            conn.execute("PRAGMA foreign_keys = OFF")
            try:
                conn.execute("BEGIN")
                if run_platform_migration(41, conn):
                    conn.execute(
                        "INSERT OR IGNORE INTO schema_migrations "
                        "(version, applied_at, description) "
                        "VALUES (41, ?, 'zhitong platform in flow tables')",
                        (_now(),),
                    )
                # 树枝缺失时跳过迁移且不落版本号，否则恢复树枝后永不重跑。
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
            finally:
                conn.execute("PRAGMA foreign_keys = ON")
