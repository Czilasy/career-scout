# -*- coding: utf-8 -*-
"""054：迁移 43 放宽 Flow/Track CHECK 的聚焦测试。"""

from __future__ import annotations

import sqlite3
import unittest
from contextlib import contextmanager
from unittest import mock

from webui.liepin.migration import LIEPIN_MIGRATION_VERSION, rebuild_flow_tables
from webui.migration_backup import (
    migration_backup_target_version,
    should_backup_before_migration,
)

OLD_DDL = (
    """
    CREATE TABLE flows (
        id TEXT PRIMARY KEY,
        profile_id TEXT NOT NULL,
        selection TEXT NOT NULL CHECK (selection IN ('all', 'boss', 'zhilian', 'zhitong', 'qiancheng')),
        start_key TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (profile_id) REFERENCES candidate_profiles(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE flow_tracks (
        id TEXT PRIMARY KEY,
        flow_id TEXT NOT NULL,
        platform TEXT NOT NULL CHECK (platform IN ('boss', 'zhilian', 'zhitong', 'qiancheng')),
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
        UNIQUE (flow_id, platform),
        FOREIGN KEY (flow_id) REFERENCES flows(id) ON DELETE CASCADE,
        FOREIGN KEY (scrape_run_id) REFERENCES search_runs(id) ON DELETE SET NULL,
        FOREIGN KEY (screen_run_id) REFERENCES screening_runs(id) ON DELETE SET NULL,
        FOREIGN KEY (result_run_id) REFERENCES screening_runs(id) ON DELETE SET NULL
    )
    """,
)


class LiepinMigrationTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:", isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        for statement in OLD_DDL:
            self.conn.execute(statement)
        self.conn.execute(
            "INSERT INTO flows VALUES ('f1', 'p1', 'zhitong', 'k1', '2026-01-01', '2026-01-01')"
        )
        self.conn.execute(
            "INSERT INTO flow_tracks (id, flow_id, platform, created_at, updated_at) "
            "VALUES ('t1', 'f1', 'zhitong', '2026-01-01', '2026-01-01')"
        )

    def tearDown(self):
        self.conn.close()

    def test_version_and_backup_gate(self):
        self.assertEqual(LIEPIN_MIGRATION_VERSION, 43)
        self.assertTrue(should_backup_before_migration(42))
        self.assertFalse(should_backup_before_migration(43))
        self.assertEqual(migration_backup_target_version(42), 43)
        self.assertEqual(migration_backup_target_version(27), 28)

    def test_rebuild_preserves_old_rows_and_accepts_five_platforms(self):
        self.conn.execute("PRAGMA foreign_keys = OFF")
        self.conn.execute("BEGIN")
        rebuild_flow_tables(self.conn)
        self.conn.execute("COMMIT")
        self.conn.execute(
            "INSERT INTO flows VALUES ('f2', 'p1', 'liepin', NULL, '2026-01-01', '2026-01-01')"
        )
        self.conn.execute(
            "INSERT INTO flow_tracks (id, flow_id, platform, created_at, updated_at) "
            "VALUES ('t2', 'f2', 'liepin', '2026-01-01', '2026-01-01')"
        )
        rows = self.conn.execute("SELECT id, platform FROM flow_tracks ORDER BY id").fetchall()
        self.assertEqual([(r["id"], r["platform"]) for r in rows], [("t1", "zhitong"), ("t2", "liepin")])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM flows").fetchone()[0], 2)
        flow_fks = {
            (row["from"], row["table"], row["to"], row["on_delete"])
            for row in self.conn.execute("PRAGMA foreign_key_list(flows)").fetchall()
        }
        track_fks = {
            (row["from"], row["table"], row["to"], row["on_delete"])
            for row in self.conn.execute("PRAGMA foreign_key_list(flow_tracks)").fetchall()
        }
        self.assertEqual(
            flow_fks,
            {("profile_id", "candidate_profiles", "id", "CASCADE")},
        )
        self.assertEqual(
            track_fks,
            {
                ("flow_id", "flows", "id", "CASCADE"),
                ("scrape_run_id", "search_runs", "id", "SET NULL"),
                ("screen_run_id", "screening_runs", "id", "SET NULL"),
                ("result_run_id", "screening_runs", "id", "SET NULL"),
            },
        )

    def test_rebuild_rejects_unknown_platform_rows(self):
        self.conn.execute("PRAGMA foreign_keys = OFF")
        self.conn.execute("PRAGMA ignore_check_constraints = ON")
        self.conn.execute(
            "INSERT INTO flow_tracks (id, flow_id, platform, created_at, updated_at) "
            "VALUES ('t9', 'f1', 'unknown', '2026-01-01', '2026-01-01')"
        )
        self.conn.execute("PRAGMA ignore_check_constraints = OFF")
        with self.assertRaises(ValueError):
            rebuild_flow_tables(self.conn)

    def test_indexes_survive_rebuild(self):
        self.conn.execute("PRAGMA foreign_keys = OFF")
        self.conn.execute("BEGIN")
        rebuild_flow_tables(self.conn)
        self.conn.execute("COMMIT")
        indexes = {
            row["name"] for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
        self.assertIn("idx_flows_profile_updated", indexes)
        self.assertIn("idx_flow_tracks_flow_status", indexes)


class LiepinMigrationSkipTests(unittest.TestCase):
    def _store(self, mixin):
        conn = sqlite3.connect(":memory:", isolation_level=None)
        conn.execute(
            "CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT, description TEXT)"
        )

        class Store(mixin):
            @contextmanager
            def _connection(self):
                yield conn

        self.conn = conn
        return Store()

    def tearDown(self):
        self.conn.close()

    def test_skipped_043_does_not_record_version(self):
        from webui.store_migrations_v11 import StoreMigrationsV11Mixin

        store = self._store(StoreMigrationsV11Mixin)
        with mock.patch("webui.store_migrations_v11.run_platform_migration", return_value=False):
            store._migration_043()
        self.assertIsNone(
            self.conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
        )


if __name__ == "__main__":
    unittest.main()
