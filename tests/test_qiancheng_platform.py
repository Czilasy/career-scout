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
        from tests.test_platform_coverage_matrix import missing_packaging_entries

        specs = tuple(platform_specs.PLATFORM_SPECS)
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        spec_texts = {
            name: (ROOT / "packaging" / name).read_text(encoding="utf-8")
            for name in ("career_scout.spec", "career_scout_macos.spec")
        }
        self.assertEqual(missing_packaging_entries(specs, pyproject, spec_texts), [])
        fake = platform_specs.PlatformSpec(
            key="fakepkg", display_name="假包", short_label="包", default_cdp_port=19396,
            profile_suffix=".fakepkg", registration_module="webui.platforms_fakepkg",
            source_factory="webui.fakepkg.source:make_fake_source",
        )
        full_spec = "fakepkg_city_codes.json\nwebui.fakepkg.source\n"
        self.assertEqual(missing_packaging_entries((fake,), pyproject, {"spec": full_spec}), [])
        lack = missing_packaging_entries((fake,), pyproject, {"spec": "webui.fakepkg.source\n"})
        self.assertTrue(any("fakepkg_city_codes.json" in item for item in lack), lack)

if __name__ == "__main__":
    unittest.main()
