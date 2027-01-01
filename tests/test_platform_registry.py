# -*- coding: utf-8 -*-
"""Phase 0：平台唯一注册点一致性测试（052 P001-P005）。"""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

from webui import platform_input_adapter, platform_migrations, platform_specs
from webui.ai_platform_adapter import resolve_platform_ai_adapter
from webui.platform_input_adapter import resolve_platform_input_adapter
from webui.platforms import KNOWN_PLATFORM_KEYS, get_platform
from webui.platforms_schema import UnknownPlatformError
from webui.source_factories import build_cdp_source


class PlatformSpecRegistryTests(unittest.TestCase):
    def test_platform_keys_derive_from_single_registry(self):
        self.assertEqual(platform_specs.platform_keys(), KNOWN_PLATFORM_KEYS)
        self.assertEqual(
            set(platform_specs.platform_keys()),
            {spec.key for spec in platform_specs.PLATFORM_SPECS},
        )

    def test_specs_are_unique_on_key_port_suffix(self):
        keys = [spec.key for spec in platform_specs.PLATFORM_SPECS]
        ports = [spec.default_cdp_port for spec in platform_specs.PLATFORM_SPECS]
        suffixes = [
            spec.profile_suffix
            for spec in platform_specs.PLATFORM_SPECS
            if spec.profile_suffix
        ]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len(ports), len(set(ports)))
        self.assertEqual(len(suffixes), len(set(suffixes)))

    def test_every_registered_platform_has_matching_spec(self):
        for key in KNOWN_PLATFORM_KEYS:
            registry = get_platform(key)
            spec = platform_specs.require_platform_spec(key)
            self.assertEqual(registry.display_name, spec.display_name)
            self.assertEqual(registry.default_cdp_port, spec.default_cdp_port)

    def test_dedupe_peers_cover_every_known_platform(self):
        for spec in platform_specs.PLATFORM_SPECS:
            self.assertTrue(spec.dedupe_peers, f"{spec.key} 缺少去重对手配置")
            for peer in spec.dedupe_peers:
                self.assertIn(peer, KNOWN_PLATFORM_KEYS)
                self.assertNotEqual(peer, spec.key)

    def test_profile_dir_derives_from_spec(self):
        self.assertEqual(
            platform_specs.derive_profile_dir("zhitong", "D:/profiles/base"),
            "D:/profiles/base.zhitong",
        )
        self.assertEqual(
            platform_specs.derive_profile_dir("zhilian", "D:/profiles/base/"),
            "D:/profiles/base.zhilian",
        )
        self.assertEqual(
            platform_specs.derive_profile_dir("boss", "D:/profiles/base"),
            "D:/profiles/base",
        )
        with self.assertRaises(ValueError):
            platform_specs.derive_profile_dir("unknown", "D:/profiles/base")

    def test_lazy_adapters_resolve_from_spec_paths(self):
        zhitong_input = resolve_platform_input_adapter("zhitong")
        self.assertEqual(zhitong_input.key, "zhitong")
        zhitong_ai = resolve_platform_ai_adapter("zhitong")
        self.assertEqual(zhitong_ai.key, "zhitong")
        boss_ai = resolve_platform_ai_adapter("boss")
        self.assertEqual(boss_ai.key, "boss")

    def test_unknown_platform_does_not_fall_back_to_boss(self):
        with self.assertRaises(UnknownPlatformError):
            resolve_platform_input_adapter("no_such_platform")
        with self.assertRaises(UnknownPlatformError):
            resolve_platform_ai_adapter("no_such_platform")

    def test_source_factory_registry_resolves_known_platforms(self):
        source = build_cdp_source(
            "zhitong",
            store=None,
            browser_account="acct",
            cdp_port=9224,
            profile_key="zhitong:acct",
            run_id="run-1",
        )
        self.assertEqual(source.platform, "zhitong")
        with self.assertRaises(UnknownPlatformError):
            build_cdp_source("no_such_platform")

    def test_source_factory_accepts_full_app_assembly_context(self):
        """app.py 把整套装配上下文传给所有工厂；树枝工厂不得因此报错。"""
        trunk_context = {
            "store": None,
            "source_class": object,
            "artifact_root": "artifact",
            "python_executable": "python",
            "browser_account": "acct",
            "run_id": "run-context",
            "in_process": False,
            "default_port": 9222,
        }
        qiancheng = build_cdp_source(
            "qiancheng", cdp_port=9225,
            profile_key="qiancheng:acct", **trunk_context,
        )
        self.assertEqual(qiancheng.platform, "qiancheng")
        zhitong = build_cdp_source(
            "zhitong", cdp_port=9224,
            profile_key="zhitong:acct", **trunk_context,
        )
        self.assertEqual(zhitong.platform, "zhitong")

    def test_source_factory_requires_frozen_identity_for_branch_platforms(self):
        trunk_context = {
            "store": None,
            "source_class": object,
            "artifact_root": "artifact",
            "python_executable": "python",
            "profile_key": "",
            "run_id": "run-missing",
            "in_process": False,
            "default_port": 9222,
        }
        for platform, port in (("zhitong", 9224), ("qiancheng", 9225)):
            self.assertIsNone(build_cdp_source(
                platform, cdp_port=port, browser_account="", **trunk_context,
            ))
            self.assertIsNone(build_cdp_source(
                platform, cdp_port=None, browser_account="acct", **trunk_context,
            ))

    def test_migration_registry_loads_registered_and_skips_missing(self):
        self.assertEqual(platform_migrations.migration_module_for(41), "webui.zhitong_migration")
        self.assertIsNotNone(platform_migrations.load_migration_runner(41))

        original = platform_migrations.importlib.import_module

        def _raise(_name):
            raise ImportError("simulated missing branch")

        platform_migrations.importlib.import_module = _raise
        try:
            self.assertIsNone(platform_migrations.load_migration_runner(41))
            self.assertFalse(platform_migrations.run_platform_migration(41, None))
        finally:
            platform_migrations.importlib.import_module = original

    def test_input_adapter_module_keeps_no_platform_literal_dict(self):
        # 懒加载字典必须由注册表派生，不再手写平台名。
        self.assertIn("zhitong", platform_input_adapter._LAZY_INPUT_ADAPTERS)
        self.assertTrue(
            platform_input_adapter._LAZY_INPUT_ADAPTERS["zhitong"].startswith("webui.")
        )

    def test_trunk_starts_when_branch_package_is_removed(self):
        """删树枝验收：阻断 webui.zhitong 后，树干导入与查表不崩。"""
        code = r"""
import importlib.abc
import sys

class Blocker(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in ("webui.zhitong", "webui.zhitong_migration") or fullname.startswith("webui.zhitong."):
            raise ImportError("simulated branch removal", name=fullname)
        return None

sys.meta_path.insert(0, Blocker())

import webui.platforms as platforms
from webui.platforms_schema import PlatformNotRegisteredError

assert "zhitong" in platforms.KNOWN_PLATFORM_KEYS
try:
    platforms.get_platform("zhitong")
except PlatformNotRegisteredError:
    pass
else:
    raise AssertionError("missing branch must not be silently registered")

# 树干装配仍可导入（应用启动路径不因缺树枝而崩）
import webui.app  # noqa: F401
import webui.result_export  # noqa: F401
import webui.platform_migrations as migrations

assert migrations.run_platform_migration(41, None) is False
print("OK")
"""
        root = Path(__file__).resolve().parent.parent
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("OK", result.stdout)


if __name__ == "__main__":
    unittest.main()
