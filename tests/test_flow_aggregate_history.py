"""聚合历史打开：/api/flows/<flow_id>/results 对已归档 result_snapshot 明细仍可读。"""

from __future__ import annotations

import pathlib
import tempfile
import unittest
from types import SimpleNamespace

from flask import Flask

from webui.flow_api import register_flow_routes
from webui.flow_service import FlowService
from webui.store import TaskStore


class FlowAggregateHistoryResultsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="cs-agg-hist-")
        self.db_path = pathlib.Path(self.temp.name) / "state" / "webui.db"
        self.store = TaskStore(str(self.db_path))
        self.profile_id = self.store.create_profile("聚合历史测试画像")["id"]
        self.enabled = {"boss": True, "zhilian": True, "zhitong": True, "qiancheng": True, "liepin": True}
        self.service = FlowService(
            self.store, platform_enabled=lambda platform: self.enabled[platform],
        )
        self.app = Flask(__name__)
        self.app.config["TESTING"] = True
        register_flow_routes(
            self.app,
            SimpleNamespace(store=self.store, flow_service=self.service),
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def test_flow_results_reads_archived_track_snapshots_jobs_and_dropped(self):
        created = self.client.post("/api/flows", json={
            "profile_id": self.profile_id,
            "selection": "all",
            "start_key": "agg-history-start-1",
            "confirmed": {"boss": True, "zhilian": True, "zhitong": True, "qiancheng": True, "liepin": True},
            "confirmed_filters": {"boss": {}, "zhilian": {}, "zhitong": {}, "qiancheng": {}, "liepin": {}},
        })
        self.assertEqual(created.status_code, 201, created.get_json())
        flow = created.get_json()["flow"]
        flow_id = flow["id"]
        tracks_by_platform = {t["platform"]: t for t in flow["tracks"]}

        boss_jobs = [
            {"job_id": "bm1", "platform_job_id": "pbm1", "platform": "boss", "title": "B匹配1", "verdict": "match"},
            {"job_id": "bm2", "platform_job_id": "pbm2", "platform": "boss", "title": "B匹配2", "verdict": "match"},
            {"job_id": "bn1", "platform_job_id": "pbn1", "platform": "boss", "title": "B不匹配1", "verdict": "not_match"},
            {"job_id": "bu1", "platform_job_id": "pbu1", "platform": "boss", "title": "B待定1", "verdict": "uncertain", "verdict_reason": "仍需人工确认"},
            {"job_id": "bu2", "platform_job_id": "pbu2", "platform": "boss", "title": "B待定2", "verdict": "uncertain", "verdict_reason": "未抓到 JD，无法精筛"},
        ]
        boss_dropped = [
            {"platform": "boss", "platform_job_id": "pbd1", "title": "B剔除1", "reason": "薪资"},
            {"platform": "boss", "platform_job_id": "pbd2", "title": "B剔除2", "reason": "城市"},
        ]
        zl_jobs = [
            {"job_id": "zm1", "platform_job_id": "pzm1", "platform": "zhilian", "title": "Z匹配1", "verdict": "match"},
            {"job_id": "zn1", "platform_job_id": "pzn1", "platform": "zhilian", "title": "Z不匹配1", "verdict": "not_match"},
            {"job_id": "zn2", "platform_job_id": "pzn2", "platform": "zhilian", "title": "Z不匹配2", "verdict": "not_match"},
            {"job_id": "zn3", "platform_job_id": "pzn3", "platform": "zhilian", "title": "Z不匹配3", "verdict": "not_match"},
            {"job_id": "zu1", "platform_job_id": "pzu1", "platform": "zhilian", "title": "Z待定1", "verdict": "uncertain", "verdict_reason": "拿不准"},
        ]
        zl_dropped = [
            {"platform": "zhilian", "platform_job_id": "pzd1", "title": "Z剔除1", "reason": "经验"},
        ]

        snapshot_ids = {}
        for platform, jobs, dropped in (
            ("boss", boss_jobs, boss_dropped),
            ("zhilian", zl_jobs, zl_dropped),
        ):
            track_id = tracks_by_platform[platform]["id"]
            snap_id = self.store.save_pipeline_result(
                {
                    "ok": True, "platform": platform, "jobs": jobs, "dropped": dropped,
                    "total_scraped": len(jobs) + len(dropped), "total_kept": len(jobs),
                    "total_matched": sum(1 for j in jobs if j["verdict"] == "match"),
                    "total_dropped": len(dropped), "profile_summary": "后端画像",
                },
                {"platform": platform}, status="done",
                execution_params={
                    "platform": platform, "flow_id": flow_id, "track_id": track_id,
                    "scrape_task_id": f"agg-scrape-{platform}",
                },
                profile_id=self.profile_id,
            )
            snapshot_ids[platform] = snap_id
            self.store.update_flow_track(
                flow_id, platform, profile_id=self.profile_id,
                status="done", stage="complete", result_run_id=snap_id,
            )

        # 将两轨结果快照标记为已归档（聚合历史轮常见状态）
        with self.store._connection() as conn:
            conn.execute(
                "UPDATE screening_runs SET archived_at = '2026-12-28T20:00:00+08:00' "
                "WHERE id IN (?, ?)",
                (snapshot_ids["boss"], snapshot_ids["zhilian"]),
            )

        # 已归档快照不会进入全局 latest —— 聚合历史必须走 flow 合流接口
        self.assertIsNone(self.store.load_latest_pipeline_result(profile_id=self.profile_id))

        resp = self.client.get(f"/api/flows/{flow_id}/results?profile_id={self.profile_id}")
        self.assertEqual(resp.status_code, 200, resp.get_json())
        results = resp.get_json()["results"]
        self.assertEqual(results["flow_id"], flow_id)
        by_platform = {t["platform"]: t for t in results["tracks"]}

        self.assertTrue(by_platform["boss"]["ai_screened"])
        self.assertTrue(by_platform["zhilian"]["ai_screened"])
        self.assertEqual(len(by_platform["boss"]["jobs"]), 5)
        self.assertEqual(len(by_platform["boss"]["dropped"]), 2)
        self.assertEqual(len(by_platform["zhilian"]["jobs"]), 5)
        self.assertEqual(len(by_platform["zhilian"]["dropped"]), 1)

        merged_jobs = [j for t in results["tracks"] for j in t["jobs"]]
        merged_dropped = [d for t in results["tracks"] for d in t["dropped"]]
        counts = {
            "match": sum(1 for j in merged_jobs if j.get("verdict") == "match"),
            "not_match": sum(1 for j in merged_jobs if j.get("verdict") in ("not_match", "mismatch")),
            "uncertain": sum(1 for j in merged_jobs if j.get("verdict") == "uncertain"),
            "dropped": len(merged_dropped),
        }
        self.assertEqual(counts, {"match": 3, "not_match": 4, "uncertain": 3, "dropped": 3})
        self.assertEqual(
            sorted(str(j.get("platform_job_id")) for j in merged_jobs),
            sorted(j["platform_job_id"] for j in boss_jobs + zl_jobs),
        )


if __name__ == "__main__":
    unittest.main()
