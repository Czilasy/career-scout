# -*- coding: utf-8 -*-
"""054：猎聘平台注册、登录空间与打包登记测试。"""

from __future__ import annotations

import unittest
from pathlib import Path

from webui import platform_specs
from webui.platforms import (
    LIEPIN_DEFAULT_CDP_PORT,
    get_platform,
    normalize_job_url,
)
from webui.platforms_checks import resolve_login_space
from webui.platforms_schema import UnknownPlatformError

ROOT = Path(__file__).resolve().parent.parent


class LiepinPlatformTests(unittest.TestCase):
    def test_registry_entry_contract(self):
        reg = get_platform("liepin")
        self.assertEqual(reg.key, "liepin")
        self.assertEqual(reg.display_name, "猎聘")
        self.assertEqual(reg.default_cdp_port, 9226)
        self.assertEqual(reg.default_cdp_port, LIEPIN_DEFAULT_CDP_PORT)
        self.assertTrue(reg.enabled_for_new_tasks)
        self.assertFalse(reg.supports_business_area)
        self.assertEqual(reg.filter_schema.platform, "liepin")
        self.assertEqual(
            [field.key for field in reg.filter_schema.fields],
            [
                "salary", "experience", "degree", "industry", "scale",
                "recruiter_activity", "finance_stage", "publish_time",
            ],
        )
        self.assertEqual(len(reg.city_catalog.entries), 370)
        activity = next(
            field for field in reg.filter_schema.fields
            if field.key == "recruiter_activity"
        )
        self.assertTrue(activity.hidden)

    def test_liepin_districts_are_empty_not_unknown_platform(self):
        from webui.location_scope import platform_districts

        self.assertEqual(platform_districts("liepin", "上海"), [])

    def test_login_space_is_isolated(self):
        space = resolve_login_space(
            "liepin", "acct", boss_profile_dir="D:/profiles/base",
        )
        self.assertEqual(space.profile_key, "liepin:acct")
        self.assertEqual(space.cdp_port, 9226)
        self.assertEqual(
            platform_specs.derive_profile_dir("liepin", "D:/profiles/base"),
            "D:/profiles/base.liepin",
        )

    def test_unknown_platform_still_rejected(self):
        with self.assertRaises(UnknownPlatformError):
            get_platform("no_such_platform")

    def test_url_normalization_goes_through_registry(self):
        self.assertEqual(
            get_platform("liepin").normalize_job_url(
                "https://www.liepin.com/job/1986597955.shtml?from=x#top"
            ),
            "https://www.liepin.com/job/1986597955.shtml",
        )
        self.assertEqual(
            normalize_job_url("liepin", "https://www.liepin.com/a/83569753.shtml"),
            "https://www.liepin.com/a/83569753.shtml",
        )
        self.assertEqual(
            get_platform("liepin").normalize_job_url(
                "https://www.zhipin.com/job_detail/1.html"
            ),
            "",
        )

    def test_packaging_registers_snapshots_and_modules(self):
        from tests.test_platform_coverage_matrix import missing_packaging_entries

        specs = tuple(platform_specs.PLATFORM_SPECS)
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        spec_texts = {
            name: (ROOT / "packaging" / name).read_text(encoding="utf-8")
            for name in ("career_scout.spec", "career_scout_macos.spec")
        }
        self.assertEqual(missing_packaging_entries(specs, pyproject, spec_texts), [])


if __name__ == "__main__":
    unittest.main()
