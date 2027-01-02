# -*- coding: utf-8 -*-
"""054：猎聘字典快照、城市表、远端参数映射测试。"""

from __future__ import annotations

import unittest
from pathlib import Path

from webui.liepin import filters as lp

ROOT = Path(__file__).resolve().parent.parent


class LiepinSnapshotTests(unittest.TestCase):
    def setUp(self):
        lp.clear_snapshot_cache()

    def test_snapshot_counts_and_sources(self):
        options = lp.load_filter_options()
        self.assertEqual(options["verified_at"], "2027-01-02")
        counts = {
            "salary": 7,
            "experience": 7,
            "degree": 7,
            "scale": 8,
            "company_nature": 8,
            "finance_stage": 9,
            "publish_time": 4,
            "job_kind": 2,
            "year_salary": 7,
            "famous_comp": 6,
        }
        for key, expected in counts.items():
            rows = lp.dictionary_options(options, key)
            self.assertEqual(len(rows), expected, key)
            for row in rows:
                self.assertTrue(row["code"] and row["label"], key)
        self.assertNotIn("", [r["code"] for r in lp.publish_time_options()])
        self.assertEqual(len(lp.industry_roots()), 15)
        self.assertEqual(len(lp.industry_leaf_codes()), 125)

    def test_city_snapshot_has_370_cities_and_no_districts(self):
        payload = lp.load_city_codes()
        self.assertEqual(payload["verified_at"], "2027-01-02")
        self.assertEqual(payload["nationwide"], {"code": "410", "name": "全国"})
        self.assertEqual(len(payload["cities"]), 370)
        self.assertEqual(len(lp.city_entries()), 370)
        for city in payload["cities"]:
            self.assertTrue(city["code"] and city["name"])
            self.assertNotIn("districts", city)
            self.assertNotEqual(city["name"], "全国")

    def test_city_lookup_does_not_cross_platform(self):
        self.assertEqual(lp.find_liepin_city("上海")["code"], "020")
        self.assertEqual(lp.find_liepin_city("020")["code"], "020")
        self.assertEqual(lp.find_liepin_city("广州")["code"], "050020")
        self.assertIsNone(lp.find_liepin_city("不存在市"))
        self.assertNotEqual(lp.find_liepin_city("上海")["code"], "020000")

    def test_remote_params_map_only_verified_effective_fields(self):
        params = lp.to_remote_params({
            "salary": ["5$10"],
            "experience": ["3$5"],
            "degree": ["040"],
            "industry": ["H0009"],
            "scale": ["030"],
            "finance_stage": ["02"],
            "publish_time": ["1"],
            "recruiter_activity": ["activity-week"],
        })
        self.assertEqual(params, {
            "workYearCode": "3$5",
            "eduLevel": "040",
            "industry": "H0009",
            "compScale": "030",
            "compStage": "02",
            "pubTime": "1",
        })
        self.assertNotIn("salaryCode", params)

    def test_remote_params_reject_unknown_or_parent_codes(self):
        params = lp.to_remote_params({
            "industry": ["H01", "H0009"],
            "salary": ["bad"],
            "finance_stage": ["99x"],
            "publish_time": [""],
        })
        self.assertEqual(params, {"industry": "H0009"})

    def test_missing_snapshot_is_safe(self):
        missing = ROOT / "data" / "does_not_exist.json"
        self.assertEqual(lp.load_filter_options(missing), {})
        self.assertEqual(lp.load_city_codes(missing), {})


if __name__ == "__main__":
    unittest.main()
