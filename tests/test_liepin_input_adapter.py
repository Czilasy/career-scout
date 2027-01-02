# -*- coding: utf-8 -*-
"""054：猎聘 plan_item 构造与校验测试。"""

from __future__ import annotations

import unittest

from webui.liepin.input_adapter import (
    LIEPIN_INPUT_ADAPTER,
    build_liepin_plan_item,
    validate_liepin_plan_item,
)


def build(**overrides):
    kwargs = {
        "keyword": "Python", "city": "上海", "location": {},
        "combo_key": "", "target_pages": 2, "start_page": 1,
        "list_output_path": None, "source_filters": {},
    }
    kwargs.update(overrides)
    return build_liepin_plan_item(**kwargs)


class LiepinInputAdapterTests(unittest.TestCase):
    def test_build_city_plan_and_validate(self):
        plan = build()
        self.assertEqual(plan["platform"], "liepin")
        self.assertEqual(plan["page_size"], 40)
        self.assertEqual(plan["city"]["platform_code"], "020")
        self.assertEqual(plan["route_city_code"], "020")
        self.assertEqual(validate_liepin_plan_item(plan), (True, "ok"))
        self.assertEqual(
            LIEPIN_INPUT_ADAPTER.compute_input_hash(plan, 2), plan["input_hash"]
        )

    def test_build_nationwide_uses_410(self):
        plan = build(city="全国")
        self.assertEqual(plan["city"]["name"], "全国")
        self.assertEqual(plan["city"]["platform_code"], "410")
        self.assertEqual(plan["route_city_code"], "410")
        self.assertEqual(validate_liepin_plan_item(plan), (True, "ok"))
        plan_default = build(city="")
        self.assertEqual(plan_default["route_city_code"], "410")

    def test_missing_keyword_and_unknown_city_rejected(self):
        with self.assertRaises(ValueError):
            build(keyword="")
        with self.assertRaises(ValueError):
            build(city="不存在市")

    def test_known_total_pages_is_optional_and_validated(self):
        plan = build(city="上海")
        ok, reason = validate_liepin_plan_item({**plan, "known_total_pages": 21})
        self.assertTrue(ok, reason)
        for bad in (-1, "21", True):
            ok, reason = validate_liepin_plan_item({**plan, "known_total_pages": bad})
            self.assertFalse(ok)
            self.assertEqual(reason, "known_total_pages_invalid")

    def test_validation_rejects_bad_inputs(self):
        plan = build()
        self.assertEqual(validate_liepin_plan_item(None)[0], False)
        self.assertEqual(validate_liepin_plan_item({**plan, "platform": "boss"})[1], "platform_mismatch")
        self.assertEqual(validate_liepin_plan_item({**plan, "filters": {}})[1], "forbidden_key:filters")
        self.assertEqual(validate_liepin_plan_item({**plan, "page_size": 20})[1], "page_size_invalid")
        self.assertEqual(validate_liepin_plan_item({**plan, "route_city_code": "410"})[1], "route_city_code_invalid")
        self.assertEqual(validate_liepin_plan_item({**plan, "district_name": "浦东新区"})[1], "district_name_invalid")
        self.assertEqual(validate_liepin_plan_item({**plan, "area_id": "x"})[1], "area_id_invalid")
        self.assertEqual(validate_liepin_plan_item({**plan, "input_hash": "bad"})[1], "input_hash_mismatch")

    def test_resume_updates_start_page_without_rehash(self):
        plan = build(target_pages=3)
        old_hash = plan["input_hash"]
        LIEPIN_INPUT_ADAPTER.apply_resume_fields(plan, start_page=2, existing_jobs=[{"platform_job_id": "1"}])
        self.assertEqual(plan["start_page"], 2)
        self.assertEqual(plan["input_hash"], old_hash)
        self.assertEqual(validate_liepin_plan_item(plan), (True, "ok"))


if __name__ == "__main__":
    unittest.main()
