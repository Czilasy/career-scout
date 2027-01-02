# -*- coding: utf-8 -*-
"""054：猎聘列表卡片解析与页内过滤测试。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from webui.liepin.list_parser import filter_page_items, parse_list_card

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "liepin" / "search_job_page_0.json"


def load_cards():
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return payload["data"]["data"]["jobCardList"]


class LiepinListParserTests(unittest.TestCase):
    def test_fixture_cards_parse_to_unified_jobs(self):
        cards = load_cards()
        self.assertEqual(len(cards), 42)
        jobs, counts = filter_page_items(cards)
        self.assertEqual(len(jobs), 42)
        self.assertEqual(counts["page_raw"], 42)
        self.assertEqual(counts["page_accepted"], 42)
        self.assertEqual(counts["invalid_row_skipped"], 0)
        first = jobs[0]
        self.assertEqual(first["platform"], "liepin")
        self.assertTrue(first["platform_job_id"])
        self.assertTrue(first["canonical_url"].startswith("https://www.liepin.com/"))
        self.assertTrue(first["title"] and first["company"])
        self.assertIn("extra", first)
        for key in ("job_kind", "top_job", "adv_view_flag", "refresh_time", "company_scale", "company_industry"):
            self.assertIn(key, first["extra"])

    def test_job_kind_link_shapes_present(self):
        jobs, _ = filter_page_items(load_cards())
        kinds = {job["extra"]["job_kind"]: job["canonical_url"] for job in jobs}
        self.assertIn("2", kinds)
        self.assertIn("/job/", kinds["2"])
        self.assertIn("1", kinds)
        self.assertIn("/a/", kinds["1"])

    def test_duplicate_and_invalid_cards(self):
        cards = load_cards()
        first_job, _ = filter_page_items([cards[0]])
        job_id = first_job[0]["platform_job_id"]
        jobs, counts = filter_page_items(
            cards[:3] + [
                {"job": {"jobId": ""}},
                {"job": {"jobId": job_id, "link": "https://evil.com/x", "title": "坏链接", "company": "某公司"}},
                {"job": {"jobId": job_id, "link": "", "title": "重复岗位"}, "comp": {"compName": "重复公司"}},
                {"job": {"jobId": "90009999", "link": "", "title": ""}, "comp": {"compName": "缺标题公司"}},
            ],
            existing_jobs=[{"platform_job_id": job_id}],
        )
        self.assertEqual(counts["duplicate_filtered"], 2)
        self.assertEqual(counts["invalid_row_skipped"], 3)
        self.assertEqual(counts["top_job_count"], 3)
        self.assertEqual(counts["adv_flag_count"], 3)
        self.assertEqual(counts["page_accepted"], 2)
        self.assertEqual(len(jobs), 2)

    def test_parse_card_rejects_missing_job_or_required_fields(self):
        self.assertIsNone(parse_list_card({}))
        self.assertIsNone(parse_list_card({"job": {"jobId": "123", "link": "https://evil.com/a.shtml"}}))
        self.assertIsNone(parse_list_card({
            "job": {"jobId": "123", "title": "缺公司", "company": ""},
            "comp": {},
        }))
        self.assertIsNone(parse_list_card({"job": {"jobId": "123", "title": "", "company": "某公司"}}))

    def test_parse_card_canonical_shape_follows_job_kind(self):
        enterprise = parse_list_card({
            "job": {"jobId": "123", "jobKind": "2", "title": "企业岗", "link": "https://www.liepin.com/a/123.shtml"},
            "comp": {"compName": "企业公司"},
        })
        headhunter = parse_list_card({
            "job": {"jobId": "123", "jobKind": "1", "title": "猎头岗", "link": "https://www.liepin.com/job/19123.shtml"},
            "comp": {"compName": "猎头公司"},
        })
        self.assertEqual(enterprise["canonical_url"], "https://www.liepin.com/job/19123.shtml")
        self.assertEqual(headhunter["canonical_url"], "https://www.liepin.com/a/123.shtml")
        self.assertEqual(headhunter["extra"]["job_kind"], "1")


if __name__ == "__main__":
    unittest.main()
