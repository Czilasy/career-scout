from __future__ import annotations

import csv
import io
import unittest

from webui.result_export import build_export_csv


def _rows(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


class ResultExportRulesTests(unittest.TestCase):
    def test_screened_export_has_four_sections_verdict_and_real_reasons(self):
        payloads = [{
            "status": "completed",
            "result": {
                "jobs": [
                    {"title": "匹配岗", "verdict": "match", "verdict_reason": "技能符合", "canonical_url": "https://a/1"},
                    {"title": "不匹配岗", "verdict": "not_match", "verdict_reason": "城市不符"},
                    {"title": "旧别名岗", "verdict": "mismatch", "verdict_reason": "学历不符", "source_url": "https://a/3"},
                    {"title": "待确认岗", "verdict": "uncertain", "verdict_reason": "缺少信息"},
                    {"title": "缺省岗", "verdict": "", "verdict_reason": "未判"},
                    {"title": "原因兜底岗", "verdict": "match", "reason": "兜底原因"},
                ],
                "dropped": [{"title": "粗筛淘汰", "reason": "薪资不符", "canonical_url": "https://a/d"}],
            },
        }]
        safe_values = []

        def safe(value):
            safe_values.append(value)
            return str(value).lstrip("=")

        text = build_export_csv(payloads, all_scraped_only=False, safe_cell=safe)
        self.assertFalse(text.startswith("\ufeff"))
        rows = _rows(text)
        self.assertEqual(rows[0] if rows else [], [
            "title", "company", "salary", "location", "experience", "degree",
            "verdict", "reason", "job_link",
        ])
        titles = [row[0] for row in rows[1:] if len(row) == 9 and row[1:] == [""] * 8]
        self.assertEqual(titles, ["匹配：", "不匹配：", "待确认：", "已筛除："])
        by_title = {row[0]: row for row in rows if row[0].endswith("岗") or row[0] == "粗筛淘汰"}
        self.assertEqual(by_title["匹配岗"][6:], ["match", "技能符合", "https://a/1"])
        self.assertEqual(by_title["原因兜底岗"][6:], ["match", "兜底原因", ""])
        self.assertEqual(by_title["不匹配岗"][6], "not_match")
        self.assertEqual(by_title["旧别名岗"][6:], ["not_match", "学历不符", "https://a/3"])
        self.assertEqual(by_title["待确认岗"][6], "uncertain")
        self.assertEqual(by_title["缺省岗"][6], "uncertain")
        self.assertEqual(by_title["粗筛淘汰"][6:], ["dropped", "薪资不符", "https://a/d"])
        self.assertIn("技能符合", safe_values)

    def test_all_sections_written_even_when_empty(self):
        rows = _rows(build_export_csv(
            [{"status": "completed", "result": {"jobs": [], "dropped": []}}],
            all_scraped_only=False,
            safe_cell=lambda value: value,
        ))
        self.assertEqual(len(rows), 5)
        self.assertEqual([row[0] for row in rows[1:]], ["匹配：", "不匹配：", "待确认：", "已筛除："])

    def test_all_scraped_only_keeps_010_two_section_format(self):
        payloads = [{
            "status": "scraped_only",
            "result": {
                "jobs": [{"title": "未筛岗", "verdict": "", "verdict_reason": "不该覆盖", "source_url": "https://s/1"}],
                "dropped": [{"title": "旧淘汰", "reason": "原淘汰原因"}],
            },
        }]
        rows = _rows(build_export_csv(payloads, all_scraped_only=True, safe_cell=lambda value: value))
        self.assertEqual(rows[0][6:] if rows else [], ["verdict", "reason", "job_link"])
        section_titles = [row[0] for row in rows[1:] if row[1:] == [""] * 8]
        self.assertEqual(section_titles, ["匹配：", "不匹配："])
        by_title = {row[0]: row for row in rows[1:] if row[1:] != [""] * 8}
        self.assertEqual(by_title["未筛岗"][6:], ["", "", "https://s/1"])
        self.assertEqual(by_title["旧淘汰"][6:], ["dropped", "原淘汰原因", ""])


if __name__ == "__main__":
    unittest.main()
