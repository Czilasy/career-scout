# -*- coding: utf-8 -*-
"""052 T012：迁移备份判定通用化测试。"""

from __future__ import annotations

import unittest
from pathlib import Path

from webui.migration_backup import (
    LEGACY_BACKUP_TARGET_VERSION,
    migration_backup_target_version,
    should_backup_before_migration,
)


class MigrationBackupTests(unittest.TestCase):
    def test_backup_gate_uses_latest_registered_version(self):
        self.assertTrue(should_backup_before_migration(41))
        self.assertTrue(should_backup_before_migration(1))
        self.assertFalse(should_backup_before_migration(42))
        self.assertFalse(should_backup_before_migration(43))
        self.assertFalse(should_backup_before_migration(0))

    def test_backup_target_naming_keeps_legacy_28(self):
        self.assertEqual(LEGACY_BACKUP_TARGET_VERSION, 28)
        self.assertEqual(migration_backup_target_version(27), 28)
        self.assertEqual(migration_backup_target_version(40), 42)
        self.assertEqual(migration_backup_target_version(41), 42)
        self.assertEqual(migration_backup_target_version(42), 42)

    def test_store_no_longer_imports_platform_migration(self):
        root = Path(__file__).resolve().parent.parent
        source = (root / "webui" / "store.py").read_text(encoding="utf-8")
        self.assertNotIn("zhitong_migration", source)
        v9 = (root / "webui" / "store_migrations_v9.py").read_text(encoding="utf-8")
        self.assertNotIn("from webui.zhitong_migration", v9)


if __name__ == "__main__":
    unittest.main()
