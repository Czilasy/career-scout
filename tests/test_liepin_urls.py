# -*- coding: utf-8 -*-
"""054：猎聘 URL 归一与计划输入 hash 测试。"""

from __future__ import annotations

import unittest

from scripts.liepin.urls import (
    build_liepin_job_url,
    compute_liepin_plan_hash,
    normalize_liepin_job_url,
)


class LiepinUrlTests(unittest.TestCase):
    def test_normalize_job_and_headhunter_links(self):
        self.assertEqual(
            normalize_liepin_job_url("https://www.liepin.com/job/1986597955.shtml?from=x#top"),
            "https://www.liepin.com/job/1986597955.shtml",
        )
        self.assertEqual(
            normalize_liepin_job_url("http://liepin.com/a/83569753.shtml"),
            "https://www.liepin.com/a/83569753.shtml",
        )
        self.assertEqual(
            normalize_liepin_job_url("/job/1990000000.shtml"),
            "https://www.liepin.com/job/1990000000.shtml",
        )

    def test_reject_non_official_or_non_detail_links(self):
        for raw in (
            "",
            "https://evil.com/job/1986597955.shtml",
            "https://www.liepin.com/company/123/",
            "https://www.liepin.com/job/abc.shtml",
            "https://www.liepin.com/job/123.shtml",
            "javascript:alert(1)",
            "https://user:pass@www.liepin.com/job/1986597955.shtml",
            "https://www.liepin.com:8443/job/1986597955.shtml",
        ):
            self.assertEqual(normalize_liepin_job_url(raw), "", raw)

    def test_build_by_job_kind(self):
        self.assertEqual(
            build_liepin_job_url("86597955", "2"),
            "https://www.liepin.com/job/1986597955.shtml",
        )
        self.assertEqual(
            build_liepin_job_url("83569753", "1"),
            "https://www.liepin.com/a/83569753.shtml",
        )
        self.assertEqual(build_liepin_job_url("", "2"), "")
        self.assertEqual(build_liepin_job_url("abc", "2"), "")

    def test_plan_hash_stable_and_sensitive_to_scope(self):
        base = {
            "keyword": "Python", "city": {"name": "上海", "platform_code": "020"},
            "route_city_code": "020",
        }
        h1 = compute_liepin_plan_hash(base, 2)
        self.assertEqual(h1, compute_liepin_plan_hash(dict(base), 2))
        self.assertNotEqual(h1, compute_liepin_plan_hash({**base, "keyword": "Java"}, 2))
        self.assertNotEqual(h1, compute_liepin_plan_hash(base, 3))


if __name__ == "__main__":
    unittest.main()
