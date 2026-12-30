# -*- coding: utf-8 -*-
"""智通筛选映射与城市快照查询测试（051 T006）。"""

from __future__ import annotations

import unittest

from webui.zhitong import filters as zt


class ZhitongRemoteParamsTest(unittest.TestCase):
    def test_salary_single_bands(self) -> None:
        self.assertEqual(
            zt.to_remote_params({"salary": ["s_0_5000"]}),
            {"maxSalary": "5000"},
        )
        self.assertEqual(
            zt.to_remote_params({"salary": ["s_5000_10000"]}),
            {"salary": "5000", "maxSalary": "10000"},
        )
        self.assertEqual(
            zt.to_remote_params({"salary": ["s_50000_inf"]}),
            {"salary": "50000"},
        )

    def test_salary_disjoint_bands_use_outer_envelope(self) -> None:
        params = zt.to_remote_params({"salary": ["s_0_5000", "s_20000_50000"]})
        self.assertEqual(params, {"maxSalary": "50000"})

    def test_empty_salary_selection_produces_no_salary_params(self) -> None:
        params = zt.to_remote_params({"salary": []})
        self.assertNotIn("salary", params)
        self.assertNotIn("maxSalary", params)

    def test_comma_values_expanded_and_deduped(self) -> None:
        params = zt.to_remote_params({
            "degree": ["5", "5,6"],
            "scale": ["3"],
            "industry": ["3", "3,7"],
        })
        self.assertEqual(params["degreeList"], "5,6")
        self.assertEqual(params["employeeNumberList"], "3")
        self.assertEqual(params["industryList"], "3,7")

    def test_experience_any_sends_no_workyear(self) -> None:
        self.assertEqual(zt.to_remote_params({"experience": ["exp_any"]}), {})
        params = zt.to_remote_params({"experience": ["exp_1_3", "exp_3_5"]})
        self.assertEqual(params["workyearRangeList"], "1_3,3_5")

    def test_private_fields_map_to_official_params(self) -> None:
        params = zt.to_remote_params({
            "company_property": ["5"],
            "welfare_tags": ["五险一金", "双休"],
            "job_category": ["10020008"],
            "update_in": ["7"],
            "urgent_only": ["1"],
            "sort_by": ["8"],
        })
        self.assertEqual(params["comPropertyList"], "5")
        self.assertEqual(params["taoLabelList"], "五险一金,双休")
        self.assertEqual(params["posTypeList"], "10020008")
        self.assertEqual(params["updateIn"], "7")
        self.assertEqual(params["urgentFlag"], "1")
        self.assertEqual(params["sortBy"], "8")

    def test_output_keys_subset_and_no_activity_mapping(self) -> None:
        params = zt.to_remote_params({
            "salary": ["s_5000_10000"],
            "experience": ["exp_1_3"],
            "degree": ["5"],
            "industry": ["3"],
            "scale": ["2"],
            "company_property": ["5"],
            "welfare_tags": ["五险"],
            "job_category": ["10020008"],
            "update_in": ["14"],
            "urgent_only": ["1"],
            "sort_by": ["0"],
            "recruiter_activity": ["week"],
            "unknown_key": ["x"],
        })
        self.assertTrue(set(params) <= zt.REMOTE_PARAM_KEYS)
        self.assertNotIn("recruiter_activity", params)
        self.assertNotIn("unknown_key", params)

    def test_invalid_single_choice_values_ignored(self) -> None:
        self.assertEqual(zt.to_remote_params({"update_in": ["999"]}), {})
        self.assertEqual(zt.to_remote_params({"sort_by": ["999"]}), {})


class ZhitongCitySnapshotTest(unittest.TestCase):
    def test_city_lookup_by_name_and_code(self) -> None:
        by_name = zt.find_zhitong_city("广州")
        self.assertIsNotNone(by_name)
        self.assertEqual(by_name["code"], "14030000")
        self.assertEqual(by_name["url_city_en"], "guangzhou")
        self.assertEqual(zt.find_zhitong_city("14030000")["name"], "广州")

    def test_nationwide_entry_is_first(self) -> None:
        entries = zt.city_entries()
        self.assertEqual(entries[0]["code"], zt.ZHITONG_NATIONWIDE_CODE)
        self.assertEqual(entries[0]["name"], "全国")
        self.assertGreater(len(entries), 100)

    def test_district_lookup_and_no_business_circle(self) -> None:
        district = zt.find_zhitong_district("广州", "天河区")
        self.assertIsNotNone(district)
        self.assertEqual(district["kind"], "district")
        self.assertEqual(zt.list_zhitong_districts("不存在城市"), [])
        self.assertEqual(zt.find_zhitong_district("深圳", "天河区"), None)

    def test_town_kind_preserved(self) -> None:
        districts = zt.list_zhitong_districts("东莞")
        self.assertTrue(districts)
        self.assertTrue(any(item.get("kind") == "town" for item in districts))


if __name__ == "__main__":
    unittest.main()
