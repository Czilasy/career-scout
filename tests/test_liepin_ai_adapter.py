# -*- coding: utf-8 -*-
"""054：猎聘 AI 平台适配器测试。"""

from __future__ import annotations

import unittest

from webui.liepin.ai_adapter import LiepinAiAdapter, parse_salary_label


class LiepinAiAdapterTests(unittest.TestCase):
    def setUp(self):
        self.adapter = LiepinAiAdapter()

    def test_option_maps_resolve_official_codes(self):
        labels, codes = self.adapter.option_maps("degree")
        self.assertEqual(labels["本科"], "040")
        self.assertEqual(codes["040"], "本科")
        self.assertEqual(self.adapter.value_code("本科", "degree"), "040")
        self.assertEqual(self.adapter.value_label("040", "degree"), "本科")
        self.assertEqual(self.adapter.value_code("A轮", "finance_stage"), "02")

    def test_salary_label_parser_and_bounds(self):
        self.assertEqual(parse_salary_label("5K-10k"), (5.0, 10.0))
        self.assertEqual(parse_salary_label("3K以下"), (0.0, 3.0))
        self.assertEqual(parse_salary_label("60K以上"), (60.0, None))
        self.assertIsNone(parse_salary_label("其他"))
        self.assertEqual(self.adapter.salary_selected_bounds(["5$10"]), [(5.0, 10.0)])
        self.assertTrue(self.adapter.salary_hard_mismatch("30-40k", ["5$10"]))
        self.assertFalse(self.adapter.salary_hard_mismatch("5-10k", ["5$10"]))
        self.assertFalse(self.adapter.salary_hard_mismatch("面议", ["5$10"]))

    def test_job_codes_and_fields(self):
        job = {
            "title": "Python 开发", "degree": "本科", "experience": "3-5年",
            "company_scale": "100-499人", "company_industry": "人工智能",
            "company_stage": "A轮", "extra": {},
        }
        self.assertEqual(self.adapter.job_degree_codes(job), {"040"})
        self.assertEqual(self.adapter.job_experience_codes(job), {"3$5"})
        self.assertEqual(self.adapter.job_scale_codes(job), {"030"})
        self.assertEqual(self.adapter.job_stage_codes(job), {"02"})
        self.assertTrue(self.adapter.job_industry_codes(job))
        self.assertIn("本科", self.adapter.screen_fields(job))
        detail = self.adapter.detail_fields(job)
        self.assertEqual(detail["company_scale"], "100-499人")
        self.assertEqual(detail["company_stage"], "A轮")
        self.assertIn("H0009", self.adapter.build_criteria_description({"industry": ["H0009"]}))

    def test_unrestricted_never_marked(self):
        self.assertFalse(self.adapter.is_unrestricted("degree", "040"))


if __name__ == "__main__":
    unittest.main()
