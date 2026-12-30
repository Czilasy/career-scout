# -*- coding: utf-8 -*-
"""智通平台注册、schema、城市目录与登录空间测试（051 T013）。"""

from __future__ import annotations

import unittest

from webui import platforms as platform_facade


class ZhitongRegistrationTest(unittest.TestCase):
    def test_registration_identity(self) -> None:
        reg = platform_facade.get_platform("zhitong")
        self.assertEqual(reg.key, "zhitong")
        self.assertEqual(reg.display_name, "智通直聘")
        self.assertEqual(reg.default_cdp_port, 9224)
        self.assertTrue(reg.enabled_for_new_tasks)
        self.assertEqual(reg.availability_reason, "")

    def test_default_ports_unchanged(self) -> None:
        self.assertEqual(platform_facade.BOSS_DEFAULT_CDP_PORT, 9222)
        self.assertEqual(platform_facade.ZHILIAN_DEFAULT_CDP_PORT, 9223)
        self.assertEqual(platform_facade.ZHITONG_DEFAULT_CDP_PORT, 9224)

    def test_schema_twelve_fields_without_other_platform_keys(self) -> None:
        schema = platform_facade.get_platform("zhitong").filter_schema
        self.assertEqual(
            schema.field_keys(),
            (
                "salary", "experience", "degree", "industry", "scale",
                "recruiter_activity", "company_property", "welfare_tags",
                "job_category", "update_in", "urgent_only", "sort_by",
            ),
        )
        self.assertNotIn("stage", schema.field_keys())
        self.assertNotIn("company_nature", schema.field_keys())
        for field in schema.fields:
            self.assertTrue(field.options, field.key)

    def test_single_choice_fields(self) -> None:
        schema = platform_facade.get_platform("zhitong").filter_schema
        for key in ("recruiter_activity", "update_in", "urgent_only", "sort_by"):
            self.assertFalse(schema.get_field(key).multiple, key)

    def test_salary_and_experience_values(self) -> None:
        schema = platform_facade.get_platform("zhitong").filter_schema
        self.assertEqual(
            schema.get_field("salary").option_values(),
            ("s_0_5000", "s_5000_10000", "s_10000_20000", "s_20000_50000", "s_50000_inf"),
        )
        self.assertEqual(
            schema.get_field("experience").option_values(),
            ("exp_any", "exp_lt1", "exp_1_3", "exp_3_5", "exp_5_10", "exp_10_plus"),
        )

    def test_filter_validation_matrix(self) -> None:
        version = platform_facade.get_platform("zhitong").filter_schema.schema_version
        with self.assertRaises(ValueError):
            platform_facade.validate_filter_values(
                "zhitong", schema_version=version, screening_fields={"stage": ["x"]},
            )
        with self.assertRaises(ValueError):
            platform_facade.validate_filter_values(
                "zhitong", schema_version=version,
                screening_fields={"company_nature": ["国企"]},
            )
        with self.assertRaises(ValueError):
            platform_facade.validate_filter_values(
                "zhitong", schema_version=version,
                screening_fields={"update_in": ["7", "14"]},
            )
        with self.assertRaises(ValueError):
            platform_facade.validate_filter_values(
                "zhitong", schema_version=version,
                screening_fields={"sort_by": ["999"]},
            )
        normalized = platform_facade.validate_filter_values(
            "zhitong", schema_version=version,
            screening_fields={
                "recruiter_activity": ["week"],
                "company_property": ["5"],
                "urgent_only": ["1"],
            },
        )
        self.assertEqual(normalized["company_property"], ["5"])
        # 私有关键词不得出现在 BOSS/智联 schema。
        boss_version = platform_facade.get_platform("boss").filter_schema.schema_version
        with self.assertRaises(ValueError):
            platform_facade.validate_filter_values(
                "boss", schema_version=boss_version,
                screening_fields={"company_property": ["5"]},
            )

    def test_fixture_integrity(self) -> None:
        self.assertEqual(
            platform_facade.check_platform_fixture_integrity("zhitong"), (True, ""),
        )


class ZhitongUrlTest(unittest.TestCase):
    def test_accepts_official_detail_paths(self) -> None:
        self.assertEqual(
            platform_facade.normalize_zhitong_job_url(
                "https://www.job5156.com/dongguan/job_abc123?from=search#x"
            ),
            "https://www.job5156.com/dongguan/job_abc123",
        )
        self.assertEqual(
            platform_facade.normalize_zhitong_job_url(
                "http://m.job5156.com/shenzhen/job_zzz"
            ),
            "https://www.job5156.com/shenzhen/job_zzz",
        )
        self.assertEqual(
            platform_facade.normalize_zhitong_job_url("/guangzhou/job_rel"),
            "https://www.job5156.com/guangzhou/job_rel",
        )
        self.assertEqual(
            platform_facade.normalize_zhitong_job_url("//www.job5156.com/dg/job_x"),
            "https://www.job5156.com/dg/job_x",
        )

    def test_rejects_non_whitelist(self) -> None:
        for raw in (
            "https://eviljob5156.com/dongguan/job_abc",
            "https://www.zhipin.com/job_detail/abc.html",
            "https://www.job5156.com/s/result?pn=1",
            "https://www.job5156.com/dongguan/company_abc",
            "https://user:pass@www.job5156.com/dongguan/job_abc",
            "https://www.job5156.com:8443/dongguan/job_abc",
            "ftp://www.job5156.com/dongguan/job_abc",
            "",
        ):
            self.assertEqual(platform_facade.normalize_zhitong_job_url(raw), "", raw)


class ZhitongLoginSpaceTest(unittest.TestCase):
    def test_login_space_and_profile_dir(self) -> None:
        space = platform_facade.resolve_login_space(
            "zhitong", "acc-1", boss_profile_dir="D:/profiles/base",
        )
        self.assertEqual(space.platform, "zhitong")
        self.assertEqual(space.profile_key, "zhitong:acc-1")
        self.assertEqual(space.cdp_port, 9224)
        self.assertEqual(
            platform_facade.derive_zhitong_profile_dir("D:/profiles/base/"),
            "D:/profiles/base.zhitong",
        )
        with self.assertRaises(ValueError):
            platform_facade.resolve_login_space(
                "zhitong", "", boss_profile_dir="D:/profiles/base",
            )

    def test_city_catalog_resolution(self) -> None:
        entry = platform_facade.resolve_platform_city("zhitong", "广州")
        self.assertEqual(entry.platform_code, "14030000")
        self.assertEqual(entry.mapping_version, 1)
        with self.assertRaises(ValueError):
            platform_facade.resolve_platform_city("zhitong", "不存在城市")


class ZhitongLeafLabelAlignmentTest(unittest.TestCase):
    """树叶单一来源：展示文案必须与官方快照一致，兜底表不得与快照漂移。"""

    def test_labels_derive_from_snapshot(self) -> None:
        from webui.platforms_zhitong import (
            _DEGREE_LABELS, _EXPERIENCE_LABELS, _SCALE_LABELS, _scale_label,
        )
        from webui.zhitong import filters as zt_filters

        experience = {
            str(row["value"]): str(row["label"])
            for row in zt_filters.experience_bands()
        }
        degree = {
            str(row["value"]): str(row["label"])
            for row in zt_filters.degree_options()
        }
        scale = {
            str(row["value"]): _scale_label(str(row["label"]))
            for row in zt_filters.com_scale_options()
        }
        self.assertEqual(_EXPERIENCE_LABELS, experience)
        self.assertEqual(_DEGREE_LABELS, degree)
        self.assertEqual(_SCALE_LABELS, scale)

    def test_fallback_tables_match_snapshot(self) -> None:
        from webui import platforms_zhitong as pz
        from webui.zhitong import filters as zt_filters

        if not zt_filters.experience_bands():
            self.skipTest("智通快照缺失，兜底表无对照")
        self.assertEqual(
            pz._FALLBACK_EXPERIENCE_LABELS,
            {str(r["value"]): str(r["label"]) for r in zt_filters.experience_bands()},
        )
        self.assertEqual(
            pz._FALLBACK_DEGREE_LABELS,
            {str(r["value"]): str(r["label"]) for r in zt_filters.degree_options()},
        )
        self.assertEqual(
            pz._FALLBACK_SCALE_LABELS,
            {
                str(r["value"]): pz._scale_label(str(r["label"]))
                for r in zt_filters.com_scale_options()
            },
        )

    def test_salary_bounds_derive_from_snapshot(self) -> None:
        from webui.zhitong import ai_adapter, filters as zt_filters

        expected = {
            str(band["value"]): (
                0.0 if band.get("lo") is None else float(band["lo"]) / 1000.0,
                None if band.get("hi") is None else float(band["hi"]) / 1000.0,
            )
            for band in zt_filters.salary_bands()
        }
        self.assertEqual(ai_adapter._SALARY_BOUNDS, expected)


if __name__ == "__main__":
    unittest.main()
