import json
import pathlib
import tempfile
import unittest

from flask import Flask

from webui.result_history import ResultHistoryService
from webui.result_history_api import register_result_history_routes
from webui.store import TaskStore


class PerfHistorySummaryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="perf-history-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "profile-perf"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'perf', '{}', '{}', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')",
                (self.profile_id,),
            )

    def tearDown(self):
        self.temp.cleanup()

    def _make_flow_with_jobs(self, start_key: str, boss_n: int, zhi_n: int, jd_len: int = 3000):
        flow = self.store.create_flow(
            profile_id=self.profile_id, selection="all", start_key=start_key,
            confirmed_filters={"boss": {}, "zhilian": {}, "zhitong": {}, "qiancheng": {}},
        )
        for platform, count in (("boss", boss_n), ("zhilian", zhi_n)):
            jobs = [
                {
                    "platform_job_id": f"{platform}-{start_key}-{i}",
                    "title": f"岗位 {i}",
                    "company": "测试公司",
                    "jd": "长职位描述" * jd_len,
                    "verdict": "match" if i % 2 == 0 else "uncertain",
                }
                for i in range(count)
            ]
            run_id = self.store.save_pipeline_result(
                {
                    "platform": platform,
                    "jobs": jobs,
                    "dropped": [],
                    "total_scraped": count,
                    "total_kept": count,
                },
                {"platform": platform},
                profile_id=self.profile_id,
                execution_params={"platform": platform, "flow_id": flow["id"]},
            )
            self.store.bind_flow_track_runs(
                flow["id"], platform, profile_id=self.profile_id, result_run_id=run_id,
            )
            self.store.update_flow_track(
                flow["id"], platform, profile_id=self.profile_id,
                status="done", stage="complete",
            )
        return flow

    def test_flow_history_returns_counts_without_job_details(self):
        flow = self._make_flow_with_jobs("perf-flow-1", 120, 80)
        full = self.store.get_flow_results(flow["id"], profile_id=self.profile_id)
        full_tracks = {t["platform"]: t for t in full["tracks"]}

        history = ResultHistoryService(self.store).list_flow_history(self.profile_id)

        self.assertEqual(len(history), 1)
        tracks = {t["platform"]: t for t in history[0]["tracks"]}
        for platform in ("boss", "zhilian"):
            track = tracks[platform]
            expected = full_tracks[platform]
            self.assertEqual(track.get("jobs", []), [])
            self.assertEqual(track.get("dropped", []), [])
            expected_count = len(expected["jobs"]) + len(expected["dropped"])
            self.assertEqual(track.get("job_count"), expected_count)
            self.assertEqual(track["screened_count"], expected["screened_count"])
            self.assertEqual(track["can_delete"], expected["can_delete"])
            self.assertEqual(track["delete_block_reason"], expected["delete_block_reason"])
            self.assertEqual(track["message"], expected["message"])
        payload_size = len(json.dumps(history, ensure_ascii=False).encode("utf-8"))
        self.assertLess(payload_size, 20_000)

    def test_flow_detail_summary_param_omits_top_level_duplicate_jobs(self):
        flow = self._make_flow_with_jobs("perf-flow-dedup", 5, 5, jd_len=10)
        app = Flask(__name__)

        class Ctx:
            pass

        ctx = Ctx()
        ctx.store = self.store
        from webui.flow_api import register_flow_routes
        register_flow_routes(app, ctx)
        client = app.test_client()

        default_resp = client.get(f"/api/flows/{flow['id']}/results?profile_id={self.profile_id}")
        self.assertEqual(default_resp.status_code, 200)
        default_body = default_resp.get_json()["results"]
        self.assertIn("jobs", default_body)
        self.assertTrue(default_body["jobs"])

        slim = client.get(
            f"/api/flows/{flow['id']}/results?profile_id={self.profile_id}&include_summary_jobs=0"
        )
        self.assertEqual(slim.status_code, 200)
        body = slim.get_json()["results"]
        self.assertNotIn("jobs", body)
        tracks = body["tracks"]
        self.assertEqual(len(tracks), 5)
        by_platform = {track["platform"]: track for track in tracks}
        self.assertIn("liepin", by_platform)
        self.assertTrue(by_platform["boss"]["jobs"])
        self.assertTrue(by_platform["zhilian"]["jobs"])

    def test_list_history_keeps_eligibility_without_per_round_whitebox_report(self):
        flow = self._make_flow_with_jobs("perf-flow-hist", 5, 5, jd_len=5)
        service = ResultHistoryService(self.store)
        items = service.list_history(profile_id=self.profile_id)
        self.assertTrue(items)
        for item in items:
            expected = self.store.analyze_history_deletion(
                item["run_id"], profile_id=item.get("profile_id"),
            )
            self.assertEqual(item["can_delete"], expected["can_delete"])
            self.assertEqual(item["delete_block_reason"], expected["delete_block_reason"])
            self.assertIsNone(item.get("integrity"))
            detail = service.get_round(item["run_id"], self.profile_id)
            self.assertIsNotNone(detail["integrity"])

    def test_batch_analyze_history_deletion_matches_individual(self):
        self._make_flow_with_jobs("perf-flow-batch", 3, 3, jd_len=5)
        targets = ["missing-target-a", "missing-target-b"]
        expected = {
            t: self.store.analyze_history_deletion(t, profile_id=self.profile_id)
            for t in targets
        }
        batch_fn = getattr(self.store, "analyze_history_deletions", None)
        self.assertTrue(callable(batch_fn), "store must provide analyze_history_deletions")
        self.assertEqual(batch_fn(targets, profile_id=self.profile_id), expected)


if __name__ == "__main__":
    unittest.main()
