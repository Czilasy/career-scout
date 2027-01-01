"""051 T041：跨平台去重三平台单向矩阵。

用真实临时 SQLite store（迁移到 41）写入 BOSS / 智联 / 智通结果快照，
再经真实去重入口收集对端与拆分，验证 BOSS、智联的对手集合不被智通或
未来平台总名单扩张污染。
"""

from __future__ import annotations

import pathlib
import tempfile
import unittest
from unittest import mock

from webui.cross_platform_dedupe import (
    DEDUPE_PEER_PLATFORMS,
    EXTRA_KEY,
    collect_other_platform_jobs,
    split_cross_platform_duplicates,
)
from webui.store import TaskStore


def _job(platform: str, job_id: str, *, company="字节跳动", title="Python开发",
         location="北京", salary="20-30K") -> dict:
    return {
        "job_id": job_id,
        "platform_job_id": job_id,
        "platform": platform,
        "company": company,
        "title": title,
        "location": location,
        "salary": salary,
        "source_url": f"https://example.com/{platform}/{job_id}",
        "canonical_url": f"https://example.com/{platform}/{job_id}",
    }


class ZhitongDedupeMatrixTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(
            prefix="cs-zhitong-dedupe-", ignore_cleanup_errors=True,
        )
        self.store = TaskStore(pathlib.Path(self.temp.name) / "webui.db")
        self.assertEqual(self.store.schema_version(), 42)
        self.same = {
            "boss": _job("boss", "boss-same"),
            "zhilian": _job("zhilian", "zhilian-same"),
            "zhitong": _job("zhitong", "zhitong-same"),
        }
        for platform, job in self.same.items():
            self.store.save_pipeline_result(
                {"jobs": [job], "dropped": [], "total_scraped": 1},
                {"platform": platform},
                profile_id="profile-1",
            )

    def tearDown(self):
        self.temp.cleanup()

    def _collect(self, platform: str):
        return collect_other_platform_jobs(self.store, platform, profile_id="profile-1")

    def test_boss_peers_only_zhilian(self):
        sources = self._collect("boss")
        self.assertEqual({item.platform for item in sources}, {"zhilian"})
        outcome = split_cross_platform_duplicates(
            [_job("boss", "boss-same")], sources, "boss",
        )
        self.assertEqual(outcome.deduped_count, 1)
        self.assertEqual(
            outcome.dropped_entries[0]["extra"][EXTRA_KEY]["platform"], "zhilian",
        )

    def test_zhilian_peers_only_boss(self):
        sources = self._collect("zhilian")
        self.assertEqual({item.platform for item in sources}, {"boss"})
        outcome = split_cross_platform_duplicates(
            [_job("zhilian", "zhilian-same")], sources, "zhilian",
        )
        self.assertEqual(outcome.deduped_count, 1)
        self.assertEqual(
            outcome.dropped_entries[0]["extra"][EXTRA_KEY]["platform"], "boss",
        )

    def test_zhitong_peers_boss_and_zhilian(self):
        sources = self._collect("zhitong")
        self.assertEqual({item.platform for item in sources}, {"boss", "zhilian"})
        outcome = split_cross_platform_duplicates(
            [_job("zhitong", "zhitong-same")], sources, "zhitong",
        )
        self.assertEqual(outcome.deduped_count, 1)
        self.assertIn("BOSS", outcome.dropped_entries[0]["reason"])
        self.assertIn(
            outcome.dropped_entries[0]["extra"][EXTRA_KEY]["platform"],
            {"boss", "zhilian"},
        )

    def test_zhitong_extra_is_not_used_by_boss_or_zhilian(self):
        self.store.save_pipeline_result(
            {"jobs": [_job("zhitong", "zhitong-only", company="甲公司", title="Java开发")],
             "dropped": [], "total_scraped": 1},
            {"platform": "zhitong"},
            profile_id="profile-1",
        )
        raw = [_job("boss", "boss-only", company="甲公司", title="Java开发")]
        self.assertEqual(
            split_cross_platform_duplicates(raw, self._collect("boss"), "boss").kept_jobs,
            raw,
        )
        self.assertEqual(
            split_cross_platform_duplicates(raw, self._collect("zhilian"), "zhilian").kept_jobs,
            raw,
        )

    def test_boss_zhilian_matrix_is_stable_when_platform_list_expands(self):
        before = {platform: self._collect(platform) for platform in ("boss", "zhilian")}
        with mock.patch("webui.platforms.KNOWN_PLATFORM_KEYS",
                        ("boss", "zhilian", "zhitong", "future_platform")), \
                mock.patch("webui.platforms_schema.KNOWN_PLATFORM_KEYS",
                           ("boss", "zhilian", "zhitong", "future_platform")):
            after = {platform: self._collect(platform) for platform in ("boss", "zhilian")}
        self.assertEqual(
            {key: {item.platform for item in value} for key, value in before.items()},
            {key: {item.platform for item in value} for key, value in after.items()},
        )
        self.assertEqual(DEDUPE_PEER_PLATFORMS["boss"], ("zhilian",))
        self.assertEqual(DEDUPE_PEER_PLATFORMS["zhilian"], ("boss",))

    def test_boss_zhilian_golden_pair_unchanged(self):
        raw = [_job("zhilian", "zhilian-same")]
        outcome = split_cross_platform_duplicates(raw, self._collect("zhilian"), "zhilian")
        self.assertEqual(outcome.kept_jobs, [])
        self.assertEqual(outcome.deduped_count, 1)
        self.assertEqual(
            outcome.dup_verdicts["zhilian-same"]["verdict"], "dropped",
        )
        self.assertIn("跨平台重复", outcome.dup_verdicts["zhilian-same"]["reason"])


if __name__ == "__main__":
    unittest.main()
