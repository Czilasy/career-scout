# -*- coding: utf-8 -*-
"""052 T011：前程无忧 URL 归一与计划 hash 测试。"""

from __future__ import annotations

import unittest

from scripts.qiancheng.urls import (
    build_qiancheng_job_url,
    compute_qiancheng_plan_hash,
    derive_city_slug_from_href,
    normalize_qiancheng_job_url,
)


class QianchengUrlTests(unittest.TestCase):
    def test_normalizes_official_detail_and_strips_tracking(self):
        self.assertEqual(
            normalize_qiancheng_job_url(
                "https://jobs.51job.com/shanghai/153287833.html?from=search&x=1#top"
            ),
            "https://jobs.51job.com/shanghai/153287833.html",
        )
        self.assertEqual(
            normalize_qiancheng_job_url("http://jobs.51job.com/shanghai/153287833.html"),
            "https://jobs.51job.com/shanghai/153287833.html",
        )
        self.assertEqual(
            normalize_qiancheng_job_url("//jobs.51job.com/shanghai/153287833.html"),
            "https://jobs.51job.com/shanghai/153287833.html",
        )

    def test_rejects_non_official_host_credentials_and_weird_paths(self):
        bad = (
            "https://evil.example.com/shanghai/153287833.html",
            "https://jobs.51job.com.evil.com/shanghai/153287833.html",
            "https://user:pass@jobs.51job.com/shanghai/153287833.html",
            "https://jobs.51job.com:8443/shanghai/153287833.html",
            "https://jobs.51job.com/pc/jobdetail",
            "https://jobs.51job.com/shanghai/abc.html",
            "ftp://jobs.51job.com/shanghai/153287833.html",
        )
        for raw in bad:
            self.assertEqual(normalize_qiancheng_job_url(raw), "", raw)

    def test_build_and_slug_helpers(self):
        self.assertEqual(
            build_qiancheng_job_url("shanghai", "153287833"),
            "https://jobs.51job.com/shanghai/153287833.html",
        )
        self.assertEqual(build_qiancheng_job_url("", "1"), "")
        self.assertEqual(build_qiancheng_job_url("shanghai", "x"), "")
        self.assertEqual(
            derive_city_slug_from_href("https://jobs.51job.com/beijing/1.html"),
            "beijing",
        )

    def test_plan_hash_is_stable_and_scope_sensitive(self):
        plan = {
            "keyword": "Python",
            "city": {"name": "上海", "platform_code": "020000"},
            "route_city_code": "020000",
        }
        first = compute_qiancheng_plan_hash(plan, 3)
        self.assertEqual(first, compute_qiancheng_plan_hash(dict(plan), 3))
        self.assertNotEqual(first, compute_qiancheng_plan_hash(plan, 4))
        changed = dict(plan)
        changed["keyword"] = "Java"
        self.assertNotEqual(first, compute_qiancheng_plan_hash(changed, 3))


if __name__ == "__main__":
    unittest.main()
