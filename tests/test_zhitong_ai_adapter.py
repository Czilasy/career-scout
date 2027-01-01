# -*- coding: utf-8 -*-
"""智通 AI 平台适配器测试（051 T014）。"""

from __future__ import annotations

import unittest

from webui import ai_filters
from webui.ai_platform_adapter import PlatformAiAdapter, resolve_platform_ai_adapter
from webui.zhitong.ai_adapter import ZhitongAiAdapter


class ZhitongAiAdapterTest(unittest.TestCase):
    def test_resolution_and_fields(self) -> None:
        adapter = resolve_platform_ai_adapter("zhitong")
        self.assertIsInstance(adapter, ZhitongAiAdapter)
        self.assertIsInstance(adapter, PlatformAiAdapter)
        self.assertEqual(adapter.key, "zhitong")
        self.assertEqual(
            adapter.filter_fields, ("experience", "degree", "scale", "industry"),
        )
        self.assertIsInstance(resolve_platform_ai_adapter("boss"), PlatformAiAdapter)
        self.assertNotIsInstance(resolve_platform_ai_adapter("boss"), ZhitongAiAdapter)

    def test_platform_normalization_keeps_zhitong(self) -> None:
        self.assertEqual(ai_filters._resolve_platform("zhitong"), "zhitong")
        self.assertEqual(ai_filters._resolve_platform("boss"), "boss")
        with self.assertRaises(ValueError):
            ai_filters._resolve_platform("unknown")

    def test_no_stage_or_company_nature_codes(self) -> None:
        adapter = ZhitongAiAdapter()
        job = {"extra": {"company_property": "民营"}}
        self.assertEqual(adapter.job_stage_codes(job), set())
        self.assertEqual(adapter.job_company_nature_codes(job), set())

    def test_option_maps_come_from_schema(self) -> None:
        adapter = ZhitongAiAdapter()
        labels, codes = adapter.option_maps("degree")
        self.assertEqual(labels["本科"], "5")
        self.assertEqual(codes["5"], "本科")
        with self.assertRaises(ValueError):
            adapter.option_maps("stage")

    def test_salary_bounds_and_hard_mismatch(self) -> None:
        adapter = ZhitongAiAdapter()
        self.assertEqual(
            adapter.salary_selected_bounds(["s_5000_10000"]), [(5.0, 10.0)],
        )
        self.assertFalse(adapter.salary_hard_mismatch("8-13K", ["s_5000_10000"]))
        self.assertTrue(adapter.salary_hard_mismatch("8-13K", ["s_20000_50000"]))
        self.assertFalse(adapter.salary_hard_mismatch("面议", ["s_20000_50000"]))
        self.assertFalse(adapter.salary_hard_mismatch("8-13K", []))

    def test_job_field_codes(self) -> None:
        adapter = ZhitongAiAdapter()
        job = {
            "experience": "经验3-5年",
            "degree": "本科",
            "extra": {
                "company_scale": "200-500",
                "company_industry": "电气机械/器材",
                "welfare_list": ["五险"],
            },
        }
        self.assertEqual(adapter.job_experience_codes(job), {"exp_3_5"})
        self.assertEqual(adapter.job_degree_codes(job), {"5"})
        self.assertEqual(adapter.job_scale_codes(job), {"3"})
        self.assertEqual(adapter.job_industry_codes(job), {"0"})

    def test_domain_selection_is_empty_not_none(self) -> None:
        # 树干调用方直接读 .labels / .has_selection，返回 None 会让 AI 阶段崩。
        selection = ZhitongAiAdapter().domain_selection({"industry": ["3"]})
        self.assertIsNotNone(selection)
        self.assertEqual(selection.labels, ())
        self.assertFalse(selection.has_selection)

    def test_criteria_description_scope(self) -> None:
        text = ZhitongAiAdapter().build_criteria_description({
            "profile_summary": "五年测试经验",
            "company_property": ["民营"],
            "update_in": ["7"],
            "urgent_only": ["1"],
            "sort_by": ["8"],
            "welfare_tags": ["五险"],
            "company_nature": ["国企"],
        })
        self.assertIn("企业性质", text)
        self.assertIn("民营", text)
        self.assertNotIn("更新时间", text)
        self.assertNotIn("急聘", text)
        self.assertNotIn("排序", text)
        self.assertNotIn("国企", text)


if __name__ == "__main__":
    unittest.main()
