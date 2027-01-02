# -*- coding: utf-8 -*-
"""054：猎聘详情载荷解析、信号分类与合并测试。"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from webui.liepin.detail_parser import (
    classify_detail_payload,
    merge_detail_into_job,
    parse_detail_payload,
    strip_html_text,
)

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "liepin"


def payload_from_fixture(name: str) -> dict:
    data = json.loads((FIX / name).read_text(encoding="utf-8"))
    fields = data["fields"]
    return {
        "url": data["url"],
        "title": fields["job_title"],
        "salary": fields["salary"],
        "properties": fields["properties"],
        "jdText": fields["jd_text"],
        "jsonLdDescription": "",
        "hasLoginWall": False,
        "hasVerification": False,
        "aboutBlank": False,
    }


class LiepinDetailParserTests(unittest.TestCase):
    def test_both_templates_parse_with_jd(self):
        for name in ("detail_enterprise.json", "detail_headhunter.json"):
            with self.subTest(name=name):
                payload = payload_from_fixture(name)
                self.assertEqual(classify_detail_payload(payload), "ok")
                parsed = parse_detail_payload(payload)
                self.assertTrue(parsed["jd"])
                self.assertFalse(parsed["detail_missing"])
                self.assertEqual(parsed["detail_source"], "dom")
                self.assertTrue(parsed["canonical_url"].startswith("https://www.liepin.com/"))

    def test_jsonld_fallback_and_html_strip(self):
        payload = payload_from_fixture("detail_enterprise.json")
        payload["jdText"] = ""
        payload["jsonLdDescription"] = "<p>岗位职责：</p><p>负责 Python 开发</p>"
        parsed = parse_detail_payload(payload)
        self.assertEqual(parsed["detail_source"], "jsonld")
        self.assertIn("岗位职责：", parsed["jd"])
        self.assertIn("负责 Python 开发", parsed["jd"])
        self.assertNotIn("<p>", parsed["jd"])
        self.assertEqual(strip_html_text("a<br/>b"), "a\nb")

    def test_missing_jd_is_honest(self):
        payload = payload_from_fixture("detail_enterprise.json")
        payload["jdText"] = ""
        parsed = parse_detail_payload(payload)
        self.assertEqual(parsed["jd"], "")
        self.assertTrue(parsed["detail_missing"])
        self.assertEqual(parsed["detail_source"], "missing")

    def test_classify_signals(self):
        self.assertEqual(classify_detail_payload({"url": "about:blank", "aboutBlank": True, "title": "", "jdText": ""}), "about_blank")
        self.assertEqual(classify_detail_payload({"url": "https://www.liepin.com/job/1.shtml", "hasVerification": True}), "verification")
        self.assertEqual(classify_detail_payload({"url": "https://www.liepin.com/job/1.shtml", "hasLoginWall": True}), "login_wall")
        self.assertEqual(classify_detail_payload({"url": "https://evil.com/job/1.shtml"}), "invalid_output")
        self.assertEqual(classify_detail_payload(None), "invalid_output")
        self.assertEqual(classify_detail_payload(json.loads((FIX / "detail_verification.json").read_text(encoding="utf-8"))), "verification")
        self.assertEqual(classify_detail_payload(json.loads((FIX / "about_blank.json").read_text(encoding="utf-8"))), "about_blank")

    def test_parse_rejects_bad_payload(self):
        with self.assertRaises(ValueError):
            parse_detail_payload({"url": "https://evil.com/a.shtml"})
        with self.assertRaises(ValueError):
            parse_detail_payload({})

    def test_merge_into_job(self):
        job = {
            "platform": "liepin", "platform_job_id": "90000000",
            "canonical_url": "https://www.liepin.com/job/1990000000.shtml",
            "title": "示例岗位", "jd": "", "extra": {"numeric_id": "90000000"},
        }
        parsed = parse_detail_payload(payload_from_fixture("detail_enterprise.json"))
        merged = merge_detail_into_job(job, parsed)
        self.assertIsNot(merged, job)
        self.assertEqual(merged["jd"], parsed["jd"])
        self.assertFalse(merged["extra"]["detail_missing"])
        self.assertEqual(merged["extra"]["detail_source"], "dom")
        self.assertIn("numeric_id", merged["extra"])
        self.assertEqual(job["jd"], "")


if __name__ == "__main__":
    unittest.main()
