# -*- coding: utf-8 -*-
"""智通 plan_item 与输入适配器测试（051 T007）。"""

from __future__ import annotations

import unittest

from webui.zhitong import input_adapter as ia


def _build(**overrides):
    params = {
        "keyword": "软件测试",
        "city": "广州",
        "location": {},
        "combo_key": "软件测试|广州",
        "target_pages": 3,
        "start_page": 1,
        "list_output_path": None,
        "source_filters": {"multiBusinessDistrict": ["x"]},
        "existing_jobs": [],
    }
    params.update(overrides)
    return ia.build_zhitong_plan_item(**params)


class ZhitongPlanItemTest(unittest.TestCase):
    def test_plan_has_exactly_allowed_keys(self) -> None:
        plan = _build()
        self.assertEqual(set(plan), set(ia.ALLOWED_PLAN_KEYS))
        self.assertEqual(plan["platform"], "zhitong")
        self.assertEqual(plan["page_size"], 20)
        self.assertNotIn("source_filters", plan)

    def test_city_snapshot_and_plain_city_area(self) -> None:
        plan = _build()
        self.assertEqual(plan["city"]["name"], "广州")
        self.assertEqual(plan["city"]["platform_code"], "14030000")
        self.assertEqual(plan["city"]["mapping_version"], 1)
        self.assertEqual(plan["area_id"], "")
        self.assertEqual(plan["route_city_code"], "14030000")

    def test_district_location_sets_area_id(self) -> None:
        plan = _build(location={
            "city_name": "广州", "district_name": "天河区",
            "city_code": "14030000", "district_code": "14030400",
        })
        self.assertEqual(plan["area_id"], "14030400")
        self.assertEqual(plan["district_name"], "天河区")
        self.assertEqual(plan["route_city_code"], "14030000")

    def test_nationwide_city_uses_sentinel(self) -> None:
        plan = _build(city="全国")
        self.assertEqual(plan["city"]["platform_code"], "national")
        self.assertEqual(plan["city"]["name"], "全国")

    def test_missing_keyword_raises(self) -> None:
        with self.assertRaises(ValueError):
            _build(keyword="  ")

    def test_unknown_city_raises_mapping_missing(self) -> None:
        with self.assertRaises(ValueError):
            _build(city="不存在城市")

    def test_input_hash_stable_and_scope_sensitive(self) -> None:
        base = _build()["input_hash"]
        self.assertEqual(len(base), 64)
        self.assertEqual(base, _build()["input_hash"])
        self.assertEqual(
            base, _build(start_page=5, existing_jobs=[{"platform_job_id": "x"}])["input_hash"],
        )
        for changed in (
            _build(keyword="Java"),
            _build(target_pages=4),
            _build(city="深圳"),
            _build(location={"district_code": "14030400"}),
        ):
            self.assertNotEqual(base, changed["input_hash"])

    def test_apply_resume_fields(self) -> None:
        plan = _build()
        ia.apply_zhitong_resume_fields(plan, 4, [{"platform_job_id": "k1"}])
        self.assertEqual(plan["start_page"], 4)
        self.assertEqual(plan["existing_jobs"], [{"platform_job_id": "k1"}])
        ia.apply_zhitong_resume_fields(plan, 2, [])
        self.assertEqual(plan["start_page"], 2)
        self.assertEqual(plan["existing_jobs"], [{"platform_job_id": "k1"}])


class ZhitongPlanValidationTest(unittest.TestCase):
    def test_valid_plan_passes(self) -> None:
        ok, reason = ia.validate_zhitong_plan_item(_build())
        self.assertTrue(ok, reason)

    def test_forbidden_keys_rejected(self) -> None:
        plan = _build()
        plan["stage"] = ["x"]
        self.assertEqual(
            ia.validate_zhitong_plan_item(plan), (False, "forbidden_key:stage"),
        )
        plan = _build()
        plan["company_nature"] = ["国企"]
        self.assertEqual(
            ia.validate_zhitong_plan_item(plan),
            (False, "forbidden_key:company_nature"),
        )

    def test_unexpected_key_rejected(self) -> None:
        plan = _build()
        plan["weird"] = 1
        self.assertEqual(
            ia.validate_zhitong_plan_item(plan), (False, "unexpected_key:weird"),
        )

    def test_hash_tamper_rejected(self) -> None:
        plan = _build()
        plan["input_hash"] = "0" * 64
        self.assertEqual(
            ia.validate_zhitong_plan_item(plan), (False, "input_hash_mismatch"),
        )

    def test_platform_and_page_size_rejected(self) -> None:
        plan = _build()
        plan["platform"] = "boss"
        self.assertEqual(ia.validate_zhitong_plan_item(plan)[1], "platform_mismatch")
        plan = _build()
        plan["page_size"] = 10
        self.assertEqual(ia.validate_zhitong_plan_item(plan)[1], "page_size_invalid")

    def test_multi_area_id_rejected(self) -> None:
        plan = _build()
        plan["area_id"] = "14030400,14030500"
        self.assertEqual(ia.validate_zhitong_plan_item(plan)[1], "area_id_invalid")


class ZhitongInputAdapterRegistryTest(unittest.TestCase):
    def test_adapter_wrapper_works(self) -> None:
        adapter = ia.ZHITONG_INPUT_ADAPTER
        self.assertEqual(adapter.key, "zhitong")
        plan = adapter.build_plan_item(
            keyword="会计", city="东莞", location={}, combo_key="会计|东莞",
            target_pages=2, start_page=1, list_output_path=None,
            source_filters={}, existing_jobs=[],
        )
        self.assertEqual(plan["platform"], "zhitong")
        self.assertEqual(len(adapter.compute_input_hash(plan, 2)), 64)
        adapter.apply_resume_fields(plan, start_page=2, existing_jobs=[])
        self.assertEqual(plan["start_page"], 2)

    def test_resolve_returns_zhitong_adapter(self) -> None:
        from webui.platform_input_adapter import resolve_platform_input_adapter

        self.assertEqual(
            resolve_platform_input_adapter("zhitong").key, "zhitong",
        )
        self.assertEqual(resolve_platform_input_adapter("boss").key, "boss")
        self.assertEqual(resolve_platform_input_adapter("zhilian").key, "zhilian")


if __name__ == "__main__":
    unittest.main()
