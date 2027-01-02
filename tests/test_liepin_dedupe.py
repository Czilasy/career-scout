# -*- coding: utf-8 -*-
"""054：猎聘跨平台去重方向与对手表测试。"""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from webui.cross_platform_dedupe import (
    DEDUPE_PEER_PLATFORMS,
    collect_other_platform_jobs,
    split_cross_platform_duplicates,
)
from webui.platform_specs import PLATFORM_SPECS, platform_keys
from webui.store import TaskStore


def _job(platform: str, job_id: str, *, company: str = "示例公司", title: str = "Python开发",
         location: str = "上海", salary: str = "20-30K") -> dict:
    return {
        "job_id": job_id, "platform_job_id": job_id, "platform": platform,
        "company": company, "title": title, "location": location, "salary": salary,
        "source_url": f"https://www.liepin.com/job/{job_id}.shtml",
        "canonical_url": f"https://www.liepin.com/job/{job_id}.shtml",
    }


class LiepinDedupeTests(unittest.TestCase):
    def test_old_four_platform_peer_tables_unchanged(self):
        self.assertEqual(DEDUPE_PEER_PLATFORMS["boss"], ("zhilian",))
        self.assertEqual(DEDUPE_PEER_PLATFORMS["zhilian"], ("boss",))
        self.assertEqual(DEDUPE_PEER_PLATFORMS["zhitong"], ("boss", "zhilian"))
        self.assertEqual(
            DEDUPE_PEER_PLATFORMS["qiancheng"], ("boss", "zhilian", "zhitong")
        )

    def test_liepin_compares_four_platforms(self):
        self.assertEqual(
            DEDUPE_PEER_PLATFORMS["liepin"],
            ("boss", "zhilian", "zhitong", "qiancheng"),
        )

    def test_every_known_platform_has_peer_config(self):
        for key in platform_keys():
            self.assertIn(key, DEDUPE_PEER_PLATFORMS)
            self.assertTrue(DEDUPE_PEER_PLATFORMS[key], key)

    def test_peer_table_derived_from_single_registry(self):
        for spec in PLATFORM_SPECS:
            self.assertEqual(DEDUPE_PEER_PLATFORMS[spec.key], spec.dedupe_peers)

    def test_liepin_job_dedupes_against_all_four_and_old_peers_ignore_liepin(self):
        with tempfile.TemporaryDirectory(prefix="liepin-dedupe-") as temp:
            store = TaskStore(pathlib.Path(temp) / "webui.db")
            self.assertEqual(store.schema_version(), 43)
            for platform, job_id in (("boss", "b1"), ("zhilian", "z1"), ("qiancheng", "q1")):
                store.save_pipeline_result(
                    {"jobs": [_job(platform, job_id)], "dropped": [], "total_scraped": 1},
                    {"platform": platform}, profile_id="profile-liepin",
                )
            sources = collect_other_platform_jobs(store, "liepin", profile_id="profile-liepin")
            self.assertEqual({item.platform for item in sources}, {"boss", "zhilian", "qiancheng"})
            outcome = split_cross_platform_duplicates(
                [_job("liepin", "l1")], sources, "liepin",
            )
            self.assertEqual(outcome.deduped_count, 1)
            self.assertEqual(outcome.kept_jobs, [])
            # 猎聘存在不应污染 BOSS / 智联的去重对手集合。
            self.assertEqual(
                {item.platform for item in collect_other_platform_jobs(
                    store, "boss", profile_id="profile-liepin")},
                {"zhilian"},
            )
            # 猎聘新岗位不会被 BOSS 的去重入口误当对手来源。
            store.save_pipeline_result(
                {"jobs": [_job("liepin", "l2", company="仅猎聘公司", title="Java开发")],
                 "dropped": [], "total_scraped": 1},
                {"platform": "liepin"}, profile_id="profile-liepin",
            )
            raw = [_job("boss", "b2", company="仅猎聘公司", title="Java开发")]
            self.assertEqual(
                split_cross_platform_duplicates(
                    raw, collect_other_platform_jobs(store, "boss", profile_id="profile-liepin"), "boss",
                ).kept_jobs,
                raw,
            )


if __name__ == "__main__":
    unittest.main()
