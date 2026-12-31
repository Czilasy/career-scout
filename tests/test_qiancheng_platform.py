# -*- coding: utf-8 -*-
"""052 T008/T018：前程无忧平台注册、登录空间与打包登记测试。"""

from __future__ import annotations

import unittest
from pathlib import Path

from webui import platform_specs
from webui.platforms import get_platform
from webui.platforms_checks import resolve_login_space
from webui.platforms_schema import UnknownPlatformError

ROOT = Path(__file__).resolve().parent.parent


class QianchengPlatformTests(unittest.TestCase):
    def test_registry_entry_contract(self):
        reg = get_platform("qiancheng")
        self.assertEqual(reg.key, "qiancheng")
        self.assertEqual(reg.display_name, "前程无忧")
        self.assertEqual(reg.default_cdp_port, 9225)
        self.assertTrue(reg.enabled_for_new_tasks)
        self.assertFalse(reg.supports_business_area)
        self.assertEqual(reg.filter_schema.platform, "qiancheng")
        self.assertEqual(
            [field.key for field in reg.filter_schema.fields],
            ["salary", "experience", "degree", "industry", "scale",
             "recruiter_activity", "company_type"],
        )
        self.assertEqual(len(reg.city_catalog.entries), 386)
        activity = next(
            field for field in reg.filter_schema.fields
            if field.key == "recruiter_activity"
        )
        self.assertTrue(activity.hidden)

    def test_qiancheng_districts_are_empty_not_unknown_platform(self):
        from webui.location_scope import platform_districts

        self.assertEqual(platform_districts("qiancheng", "上海"), [])

    def test_login_space_is_isolated(self):
        space = resolve_login_space(
            "qiancheng", "acct", boss_profile_dir="D:/profiles/base",
        )
        self.assertEqual(space.profile_key, "qiancheng:acct")
        self.assertEqual(space.cdp_port, 9225)
        self.assertEqual(
            platform_specs.derive_profile_dir("qiancheng", "D:/profiles/base"),
            "D:/profiles/base.qiancheng",
        )

    def test_unknown_platform_still_rejected(self):
        with self.assertRaises(UnknownPlatformError):
            get_platform("no_such_platform")

    def test_url_normalization_goes_through_registry(self):
        reg = get_platform("qiancheng")
        self.assertEqual(
            reg.normalize_job_url("https://jobs.51job.com/shanghai/1.html?from=x"),
            "https://jobs.51job.com/shanghai/1.html",
        )
        self.assertEqual(reg.normalize_job_url("https://www.zhipin.com/job_detail/1.html"), "")

    def test_packaging_registers_snapshots(self):
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("data/qiancheng_city_codes.json", pyproject)
        self.assertIn("data/qiancheng_filter_options.json", pyproject)
        for name in ("career_scout.spec", "career_scout_macos.spec"):
            text = (ROOT / "packaging" / name).read_text(encoding="utf-8")
            self.assertIn("qiancheng_city_codes.json", text, name)
            self.assertIn("qiancheng_filter_options.json", text, name)
            # 注册表用字符串路径懒加载适配器，打包必须显式收集。
            for module in (
                "webui.zhitong.ai_adapter",
                "webui.zhitong.input_adapter",
                "webui.zhitong.source",
                "webui.zhitong_migration",
                "webui.qiancheng.ai_adapter",
                "webui.qiancheng.input_adapter",
                "webui.qiancheng.source",
                "webui.qiancheng_migration",
            ):
                self.assertIn(module, text, name)


if __name__ == "__main__":
    unittest.main()
