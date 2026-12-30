"""051 T010-T012：迁移 41 放宽 flows / flow_tracks CHECK 的聚焦测试。"""

from __future__ import annotations

import sqlite3
import unittest

from webui.zhitong_migration import (
    ZHITONG_MIGRATION_VERSION,
    migration_backup_target_version,
    precheck_legacy_rows,
    rebuild_flow_tables,
    should_backup_before_migration,
)

OLD_DDL = (
    """
    CREATE TABLE flows (
        id TEXT PRIMARY KEY,
        profile_id TEXT NOT NULL,
        selection TEXT NOT NULL CHECK (selection IN ('all', 'boss', 'zhilian')),
        start_key TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE flow_tracks (
        id TEXT PRIMARY KEY,
        flow_id TEXT NOT NULL,
        platform TEXT NOT NULL CHECK (platform IN ('boss', 'zhilian')),
        scrape_run_id TEXT,
        screen_run_id TEXT,
        result_run_id TEXT,
        confirmed_filters_snapshot TEXT NOT NULL DEFAULT '{}',
        submission_snapshot_json TEXT NOT NULL DEFAULT '{}',
        status TEXT NOT NULL DEFAULT 'queued',
        stage TEXT NOT NULL DEFAULT 'pending',
        error_code TEXT,
        reason TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (flow_id, platform)
    )
    """,
)


class ZhitongMigrationTest(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:", isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        for statement in OLD_DDL:
            self.conn.execute(statement)
        self.conn.execute(
            "INSERT INTO flows VALUES ('f1', 'p1', 'boss', 'k1', '2026-01-01', '2026-01-01')"
        )
        self.conn.execute(
            "INSERT INTO flow_tracks (id, flow_id, platform, created_at, updated_at) "
            "VALUES ('t1', 'f1', 'zhilian', '2026-01-01', '2026-01-01')"
        )

    def tearDown(self):
        self.conn.close()

    def test_version_and_backup_target(self):
        self.assertEqual(ZHITONG_MIGRATION_VERSION, 41)
        self.assertTrue(should_backup_before_migration(40))
        self.assertFalse(should_backup_before_migration(41))
        self.assertEqual(migration_backup_target_version(27), 28)
        self.assertEqual(migration_backup_target_version(40), 41)

    def test_rebuild_preserves_rows_and_accepts_zhitong(self):
        self.conn.execute("PRAGMA foreign_keys = OFF")
        self.conn.execute("BEGIN")
        rebuild_flow_tables(self.conn)
        self.conn.execute(
            "INSERT INTO flows VALUES ('f2', 'p1', 'zhitong', 'k2', '2026-01-02', '2026-01-02')"
        )
        self.conn.execute(
            "INSERT INTO flow_tracks (id, flow_id, platform, created_at, updated_at) "
            "VALUES ('t2', 'f2', 'zhitong', '2026-01-02', '2026-01-02')"
        )
        self.conn.commit()

        self.assertEqual(
            [row["id"] for row in self.conn.execute("SELECT id FROM flows ORDER BY id")],
            ["f1", "f2"],
        )
        self.assertEqual(
            [row["platform"] for row in self.conn.execute(
                "SELECT platform FROM flow_tracks ORDER BY id")],
            ["zhilian", "zhitong"],
        )
        indexes = {row["name"] for row in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index'")}
        self.assertIn("idx_flows_profile_start_key", indexes)
        self.assertIn("idx_flow_tracks_flow_status", indexes)

    def test_precheck_rejects_values_outside_legacy_domain(self):
        self.conn.execute("PRAGMA ignore_check_constraints = ON")
        self.conn.execute(
            "INSERT INTO flows VALUES ('f2', 'p1', 'zhitong', NULL, '2026-01-02', '2026-01-02')"
        )
        with self.assertRaises(ValueError):
            precheck_legacy_rows(self.conn)


if __name__ == "__main__":
    unittest.main()
