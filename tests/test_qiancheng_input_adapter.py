# -*- coding: utf-8 -*-
"""052 T024：前程无忧计划输入适配器测试。"""

from __future__ import annotations

import unittest

from webui.qiancheng.input_adapter import (
    QIANCHENG_INPUT_ADAPTER,
    build_qiancheng_plan_item,
    validate_qiancheng_plan_item,
)


class QianchengInputAdapterTests(unittest.TestCase):
    def _build(self, city="上海"):
        return build_qiancheng_plan_item(
            keyword="Python",
            city=city,
            location={},
            combo_key="",
            target_pages=2,
            start_page=1,
            list_output_path=None,
            source_filters={},
        )

    def test_city_plan_uses_official_code(self):
        plan = self._build("上海")
        self.assertEqual(plan["platform"], "qiancheng")
        self.assertEqual(plan["city"]["platform_code"], "020000")
        self.assertEqual(plan["route_city_code"], "020000")
        self.assertEqual(plan["page_size"], 20)
        ok, reason = validate_qiancheng_plan_item(plan)
        self.assertEqual((ok, reason), (True, "ok"))

    def test_nationwide_has_no_sentinel_code(self):
        plan = self._build("")
        self.assertEqual(plan["city"]["name"], "全国")
        self.assertEqual(plan["city"]["platform_code"], "")
        self.assertEqual(plan["route_city_code"], "")
        self.assertEqual(validate_qiancheng_plan_item(plan), (True, "ok"))

    def test_unknown_city_is_rejected_before_plan(self):
        with self.assertRaises(ValueError):
            self._build("不存在市")

    def test_hash_drift_and_forbidden_keys_are_rejected(self):
        plan = self._build()
        drifted = dict(plan)
        drifted["target_pages"] = 3
        self.assertEqual(
            validate_qiancheng_plan_item(drifted), (False, "input_hash_mismatch")
        )
        forbidden = dict(plan)
        forbidden["company_type"] = ["04"]
        self.assertEqual(
            validate_qiancheng_plan_item(forbidden),
            (False, "forbidden_key:company_type"),
        )

    def test_district_keys_must_stay_empty(self):
        plan = self._build()
        plan["area_id"] = "020100"
        plan["input_hash"] = QIANCHENG_INPUT_ADAPTER.compute_input_hash(plan, 2)
        self.assertEqual(validate_qiancheng_plan_item(plan), (False, "area_id_invalid"))

    def test_resume_keeps_hash_and_updates_page(self):
        plan = self._build()
        original = plan["input_hash"]
        QIANCHENG_INPUT_ADAPTER.apply_resume_fields(
            plan, start_page=2, existing_jobs=[{"platform_job_id": "1"}],
        )
        self.assertEqual(plan["start_page"], 2)
        self.assertEqual(plan["input_hash"], original)
        self.assertEqual(plan["existing_jobs"], [{"platform_job_id": "1"}])


if __name__ == "__main__":
    unittest.main()
