# -*- coding: utf-8 -*-
"""052 T010：前程无忧 AI 适配器测试。"""

from __future__ import annotations

import unittest

from webui.qiancheng.ai_adapter import QianchengAiAdapter, parse_salary_label


class QianchengAiAdapterTests(unittest.TestCase):
    def setUp(self):
        self.adapter = QianchengAiAdapter()

    def test_official_salary_labels_parse_to_thousands(self):
        self.assertEqual(parse_salary_label("2千以下"), (0.0, 2.0))
        self.assertEqual(parse_salary_label("2-3千"), (2.0, 3.0))
        self.assertEqual(parse_salary_label("3-4.5千"), (3.0, 4.5))
        self.assertEqual(parse_salary_label("0.8-1万"), (8.0, 10.0))
        self.assertEqual(parse_salary_label("5万以上"), (50.0, None))
        self.assertIsNone(parse_salary_label("面议"))

    def test_option_maps_come_from_registry_schema(self):
        labels, codes = self.adapter.option_maps("degree")
        self.assertEqual(labels["本科"], "04")
        self.assertEqual(codes["04"], "本科")

    def test_unrestricted_codes(self):
        self.assertTrue(self.adapter.is_unrestricted("experience", "06"))
        self.assertTrue(self.adapter.is_unrestricted("degree", "07"))
        self.assertFalse(self.adapter.is_unrestricted("experience", "03"))

    def test_job_codes_read_extra_fields(self):
        job = {"extra": {"company_scale": "500-1000人", "degree": "本科"}}
        self.assertIn("04", self.adapter.job_degree_codes(job))
        self.assertEqual(self.adapter.job_scale_codes(job), {"04"})

    def test_industry_root_expands_to_leaf_codes(self):
        job = {"extra": {"company_industry": "互联网/IT/电子/通信"}}
        codes = self.adapter.job_industry_codes(job)
        self.assertGreaterEqual(len(codes), 10)
        self.assertNotIn("100", codes)

    def test_salary_hard_mismatch(self):
        self.assertFalse(self.adapter.salary_hard_mismatch("15-20K", ["08"]))
        self.assertTrue(self.adapter.salary_hard_mismatch("30-40K", ["02"]))

    def test_domain_selection_is_empty_not_none(self):
        selection = self.adapter.domain_selection({})
        self.assertFalse(selection.has_selection)


if __name__ == "__main__":
    unittest.main()
