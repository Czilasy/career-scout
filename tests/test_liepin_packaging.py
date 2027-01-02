# -*- coding: utf-8 -*-
"""054：猎聘打包数据与懒加载模块登记测试。"""

from __future__ import annotations

import unittest
from pathlib import Path

from tests.test_platform_coverage_matrix import missing_packaging_entries
from webui import platform_specs

ROOT = Path(__file__).resolve().parent.parent


class LiepinPackagingTests(unittest.TestCase):
    def test_liepin_snapshots_and_modules_are_packaged(self):
        specs = tuple(platform_specs.PLATFORM_SPECS)
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        spec_texts = {
            name: (ROOT / "packaging" / name).read_text(encoding="utf-8")
            for name in ("career_scout.spec", "career_scout_macos.spec")
        }
        self.assertEqual(missing_packaging_entries(specs, pyproject, spec_texts), [])
        for rel in ("data/liepin_city_codes.json", "data/liepin_filter_options.json"):
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_liepin_data_files_present_in_both_specs(self):
        for name in ("career_scout.spec", "career_scout_macos.spec"):
            text = (ROOT / "packaging" / name).read_text(encoding="utf-8")
            for filename in ("liepin_city_codes.json", "liepin_filter_options.json"):
                self.assertIn(filename, text, name)
            for module in (
                "webui.liepin.input_adapter", "webui.liepin.ai_adapter",
                "webui.liepin.source", "webui.liepin.migration",
                "webui.store_migrations_v11",
            ):
                self.assertIn(module, text, name)


if __name__ == "__main__":
    unittest.main()
