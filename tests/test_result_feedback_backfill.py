"""049 修复 19：岗位反馈标记三入口回填与取消后无残留一致性测试。"""

import pathlib
import sqlite3
import tempfile
import unittest

from webui.app import create_app
from webui.job_feedback import JobFeedbackService
from webui.result_feedback_backfill import apply_job_feedback_marks


def _job(key: str, title: str, verdict: str = "match") -> dict:
    url = f"https://www.zhipin.com/job_detail/{key}.html"
    return {
        "job_id": key,
        "platform": "boss",
        "platform_job_id": key,
        "title": title,
        "company": "示例公司",
        "salary": "20K",
        "location": "上海",
        "jd": "负责后端开发与系统设计",
        "job_link": url,
        "source_url": url,
        "canonical_url": url,
        "verdict": verdict,
        "verdict_reason": "符合岗位要求" if verdict == "match" else "方向不符",
    }


class ResultFeedbackBackfillTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        root = pathlib.Path(self.temp.name)
        self.app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "RESULT_DIR": str(root / "results"),
            "DB_PATH": str(root / "state" / "webui.db"),
        })
        self.client = self.app.test_client()
        token = self.client.get("/api/session").get_json()["token"]
        self.client.environ_base["HTTP_X_BOSS_TOKEN"] = token
        self.store = self.app.config["TASK_STORE"]
        self.pid = self.store.create_profile("反馈回填画像")["id"]

        self.job_a = _job("fb-a-001", "收藏岗", "match")
        self.job_b = _job("fb-b-001", "不感兴趣岗", "not_match")
        self.job_c = _job("fb-c-001", "已投递岗", "match")
        self.job_d = _job("fb-d-001", "普通岗", "match")
        drop_job = {**_job("fb-drop-001", "筛除岗", "not_match"), "reason": "经验不符"}

        result = {
            "ok": True,
            "jobs": [self.job_a, self.job_b, self.job_c, self.job_d],
            "dropped": [drop_job],
            "total_scraped": 5,
            "total_kept": 4,
            "total_matched": 3,
            "total_dropped": 1,
        }
        flow = self.store.create_flow(
            profile_id=self.pid, selection="boss",
            start_key="t021-backfill-flow", confirmed_filters={"boss": {}},
        )
        track = flow["tracks"][0]
        self.flow_id = flow["id"]
        self.run_id = self.store.save_pipeline_result(
            result,
            {"platform": "boss", "keyword": "Python"},
            status="done",
            execution_params={"platform": "boss", "flow_id": flow["id"], "track_id": track["id"]},
            profile_id=self.pid,
        )
        self.store.update_flow_track(
            self.flow_id, "boss", profile_id=self.pid,
            status="done", stage="complete", result_run_id=self.run_id,
        )

    def tearDown(self):
        self.temp.cleanup()

    def _post_feedback(self, path: str, job: dict):
        resp = self.client.post(path, json={"profile_id": self.pid, "job": job})
        self.assertEqual(resp.status_code, 200, resp.get_data(as_text=True))
        return resp.get_json()

    def _mark_c_applied(self):
        up = self.store.upsert_job(
            platform="boss", platform_job_id=self.job_c["platform_job_id"],
            canonical_url=self.job_c["canonical_url"], title=self.job_c["title"],
            company="示例公司", salary="20K", location="上海", jd=self.job_c["jd"],
        )
        self.assertTrue(up["ok"], up)
        JobFeedbackService(self.store).execute_action(
            request_id="t021-applied-c", profile_id=self.pid,
            job={"job_id": up["job_id"]}, action="mark_applied",
            applied_at="2026-10-01T00:00:00Z",
        )

    def _four_job_lists(self) -> list[list[dict]]:
        latest = self.client.get(
            f"/api/latest-pipeline-result?run_id={self.run_id}&profile_id={self.pid}"
        )
        self.assertEqual(latest.status_code, 200)
        self.assertTrue(latest.get_json()["has_result"])

        flow_resp = self.client.get(f"/api/flows/{self.flow_id}/results?profile_id={self.pid}")
        self.assertEqual(flow_resp.status_code, 200, flow_resp.get_data(as_text=True))
        flow_results = flow_resp.get_json()["results"]
        track = next(t for t in flow_results["tracks"] if t["platform"] == "boss")

        hist = self.client.get(f"/api/result-history/{self.run_id}?profile_id={self.pid}")
        self.assertEqual(hist.status_code, 200)
        return [
            latest.get_json()["result"]["jobs"],
            track["jobs"],
            flow_results["jobs"],
            hist.get_json()["result"]["jobs"],
        ]

    def _by_key(self, rows: list[dict], key: str) -> dict:
        return next(r for r in rows if r.get("platform_job_id") == key)

    def test_three_endpoints_backfill_marks_consistently_and_cancel_leaves_no_residue(self):
        self._post_feedback("/api/pipeline/jobs/interest", self.job_a)
        self._post_feedback("/api/pipeline/jobs/reject", self.job_b)
        self._mark_c_applied()

        lists = self._four_job_lists()
        for rows in lists:
            self.assertEqual(self._by_key(rows, "fb-a-001").get("_marked"), "interested")
            self.assertEqual(self._by_key(rows, "fb-b-001").get("_marked"), "rejected")
            c_row = self._by_key(rows, "fb-c-001")
            self.assertIs(c_row.get("_applied"), True)
            self.assertNotIn("_marked", c_row)
            d_row = self._by_key(rows, "fb-d-001")
            self.assertNotIn("_marked", d_row)
            self.assertNotIn("_applied", d_row)

        # 取消收藏后最新/Flow/历史详情同步不再带 interested 残留。
        self._post_feedback("/api/pipeline/jobs/interest/cancel", self.job_a)
        for rows in self._four_job_lists():
            self.assertNotIn("_marked", self._by_key(rows, "fb-a-001"))
            self.assertEqual(self._by_key(rows, "fb-b-001").get("_marked"), "rejected")

        # 撤销不感兴趣后同样无 rejected 残留。
        self._post_feedback("/api/pipeline/jobs/reject/cancel", self.job_b)
        for rows in self._four_job_lists():
            self.assertNotIn("_marked", self._by_key(rows, "fb-b-001"))

    def test_flow_track_dropped_rows_are_backfilled_too(self):
        drop_url = "https://www.zhipin.com/job_detail/fb-drop-001.html"
        drop_payload = {
            "platform": "boss", "platform_job_id": "fb-drop-001",
            "title": "筛除岗", "canonical_url": drop_url,
            "job_link": drop_url, "source_url": drop_url,
        }
        self._post_feedback("/api/pipeline/jobs/reject", drop_payload)

        def _read_dropped():
            flow_resp = self.client.get(f"/api/flows/{self.flow_id}/results?profile_id={self.pid}")
            self.assertEqual(flow_resp.status_code, 200)
            track = next(t for t in flow_resp.get_json()["results"]["tracks"] if t["platform"] == "boss")
            hist = self.client.get(f"/api/result-history/{self.run_id}?profile_id={self.pid}")
            self.assertEqual(hist.status_code, 200)
            return track["dropped"][0], hist.get_json()["result"]["dropped"][0]

        flow_drop, hist_drop = _read_dropped()
        self.assertEqual(flow_drop.get("_marked"), "rejected")
        self.assertEqual(hist_drop.get("_marked"), "rejected")
        self.assertEqual(flow_drop.get("reason"), "经验不符")

        self._post_feedback("/api/pipeline/jobs/reject/cancel", drop_payload)
        flow_drop, hist_drop = _read_dropped()
        self.assertNotIn("_marked", flow_drop)
        self.assertNotIn("_marked", hist_drop)

    def test_helper_clears_stale_keys_and_handles_invalid_profile_and_read_failure(self):
        stale = [
            {**self.job_a, "_marked": "interested", "_applied": True},
            None,
        ]
        out = apply_job_feedback_marks(self.store, self.pid, stale)
        self.assertIsNotNone(out[0])
        self.assertNotIn("_marked", out[0])
        self.assertNotIn("_applied", out[0])

        # 无效画像不报错且不保留旧标记。
        invalid = apply_job_feedback_marks(self.store, "no-such-profile", [dict(stale[0])])
        self.assertNotIn("_marked", invalid[0])

        # 画像隔离：其它画像的收藏不应写到当前画像岗位行上。
        other_pid = self.store.create_profile("另一画像")["id"]
        self._post_feedback("/api/pipeline/jobs/interest", self.job_a)
        # 上面收藏在 self.pid 下；另造一条属于 other_profile 的收藏验证不串画像。
        store_like = self.store
        cross = apply_job_feedback_marks(store_like, other_pid, [dict(self.job_a)])
        self.assertNotIn("_marked", cross[0])

        # 存储读取异常时按降级返回已清理标记的数据，不抛异常。
        class _FailingStore:
            def __init__(self, inner):
                self._inner = inner

            def get_profile(self, pid):
                return self._inner.get_profile(pid)

            def list_screening_interested(self, pid):
                raise sqlite3.OperationalError("database is locked")

        degraded = apply_job_feedback_marks(_FailingStore(self.store), self.pid, [dict(stale[0])])
        self.assertNotIn("_marked", degraded[0])


if __name__ == "__main__":
    unittest.main()
