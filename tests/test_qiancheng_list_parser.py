# -*- coding: utf-8 -*-
"""052 T023：前程无忧列表解析与推广/过期剔除测试。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from webui.qiancheng.list_parser import filter_page_items, parse_list_row

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "qiancheng"


def _load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class QianchengListParserTests(unittest.TestCase):
    def test_maps_contract_fields_and_list_jd(self):
        item = _load("list_page_1.json")["resultbody"]["job"]["items"][0]
        job = parse_list_row(item)
        self.assertIsNotNone(job)
        assert job is not None
        self.assertEqual(job["platform"], "qiancheng")
        self.assertEqual(job["platform_job_id"], item["jobId"])
        self.assertEqual(job["canonical_url"], f"https://jobs.51job.com/shanghai/{item['jobId']}.html")
        self.assertEqual(job["title"], item["jobName"])
        self.assertEqual(job["company"], item["fullCompanyName"])
        self.assertEqual(job["salary"], item["provideSalaryString"])
        self.assertEqual(job["experience"], item["workYearString"])
        self.assertEqual(job["degree"], item["degreeString"])
        self.assertIn("浦东新区", job["location"])
        self.assertTrue(job["jd"])
        self.assertEqual(job["extra"]["salary_min"], item["jobSalaryMin"])
        self.assertEqual(job["extra"]["salary_max"], item["jobSalaryMax"])
        self.assertEqual(job["extra"]["company_scale"], item["companySizeString"])
        self.assertEqual(job["extra"]["company_type_label"], item["companyTypeString"])
        self.assertEqual(job["extra"]["company_industry"], item["industryType1Str"])
        self.assertEqual(job["extra"]["hr_name"], item["hrName"])
        self.assertEqual(job["extra"]["hr_position"], item["hrPosition"])
        self.assertEqual(job["extra"]["city_code"], item["jobAreaLevelDetail"]["cityCode"])

    def test_invalid_rows_are_skipped_not_guessed(self):
        self.assertIsNone(parse_list_row({"jobName": "x"}))
        self.assertIsNone(parse_list_row({"jobId": "1", "jobHref": "https://evil.com/a/1.html"}))

    def test_promotion_and_expire_are_filtered_with_counts(self):
        items = _load("promotion_expire.json")["resultbody"]["job"]["items"]
        jobs, counts = filter_page_items(items)
        self.assertEqual(counts["promotion_filtered"], 1)
        self.assertEqual(counts["expired_filtered"], 1)
        self.assertEqual(counts["page_accepted"], 1)
        self.assertEqual(len(jobs), 1)

    def test_page_dedupes_against_existing_jobs(self):
        items = _load("all_duplicate_page.json")["resultbody"]["job"]["items"]
        existing = [{"platform_job_id": str(item["jobId"])} for item in items]
        jobs, counts = filter_page_items(items, existing_jobs=existing)
        self.assertEqual(jobs, [])
        self.assertEqual(counts["duplicate_filtered"], len(items))

    def test_empty_jd_is_kept_as_missing(self):
        item = dict(_load("list_page_1.json")["resultbody"]["job"]["items"][0])
        item["jobDescribe"] = ""
        job = parse_list_row(item)
        self.assertIsNotNone(job)
        assert job is not None
        self.assertEqual(job["jd"], "")


if __name__ == "__main__":
    unittest.main()
