import pathlib
import tempfile
import threading
import unittest
from types import SimpleNamespace

from flask import Flask

from webui.app import create_app
from webui.flow_api import register_flow_routes
from webui.flow_abandon import FlowHasActiveTasksError, abandon_unfinished_flow
from webui.flow_run_lifecycle import sync_flow_track_after_scrape
from webui.flow_service import FlowService
from webui.store import TaskStore


class FlowAbandonTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="flow-abandon-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = self.store.create_profile("放弃画像")["id"]
        self.other_profile = self.store.create_profile("其他画像")["id"]
        self.flow = self.store.create_flow(
            profile_id=self.profile_id,
            selection="all",
            start_key="abandon-flow",
            confirmed_filters={"boss": {}, "zhilian": {}, "zhitong": {}, "qiancheng": {}},
        )
        self.ctx = SimpleNamespace(
            store=self.store,
            flow_service=None,
            tasks={},
            lock=threading.Lock(),
        )
        self.app = Flask(__name__)
        register_flow_routes(self.app, self.ctx)
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def _abandon(self):
        return self.client.post(
            f"/api/flows/{self.flow['id']}/abandon",
            json={"profile_id": self.profile_id},
        )

    def _track(self, platform="boss"):
        flow = self.store.get_flow(self.flow["id"], profile_id=self.profile_id)
        return next(item for item in flow["tracks"] if item["platform"] == platform)

    def test_active_in_process_task_returns_409_and_keeps_tracks(self):
        self.ctx.tasks["task-live"] = {"flow_id": self.flow["id"], "status": "running"}
        response = self._abandon()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()["error_code"], "flow_has_active_tasks")
        self.assertEqual(self._track()["status"], "queued")
        self.ctx.tasks["task-live"] = {
            "flow_id": self.flow["id"], "status": "preparing", "stage": "preflight",
        }
        self.assertEqual(self._abandon().status_code, 409)

    def test_durable_running_or_queued_task_blocks_abandon_but_paused_track_does_not(self):
        run = self.store.create_screening_run(
            "screen-running",
            profile_id=self.profile_id,
            execution_params={"platform": "boss"},
        )
        self.assertEqual(run["status"], "queued")
        self.store.update_flow_track(
            self.flow["id"], "boss", profile_id=self.profile_id, screen_run_id=run["id"]
        )
        response = self._abandon()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self._track()["status"], "queued")

        with self.store._connection() as conn:
            conn.execute(
                "UPDATE screening_runs SET status = 'paused' WHERE id = ?", (run["id"],)
            )
        self.store.update_flow_track(
            self.flow["id"], "boss", profile_id=self.profile_id, status="paused"
        )
        response = self._abandon()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["flow"]["status"], "stopped")
        self.assertEqual(self._track("zhilian")["status"], "cancelled")
        self.assertEqual(self._track("zhilian")["error_code"], "user_cancelled")

    def test_scrape_ledger_closes_on_success_so_abandon_is_allowed(self):
        """抓取成功后账本必须落终态，否则同进程内放弃已抓取轮会被 409 拦住。"""
        search = self.store.create_search_run(
            self.profile_id, {"platform": "boss", "flow_id": self.flow["id"]}, "scrape",
        )
        run_id = search["id"]
        self.store.create_screening_run(
            run_id,
            profile_id=self.profile_id,
            execution_params={
                "platform": "boss", "flow_id": self.flow["id"],
                "profile_id": self.profile_id,
            },
        )
        self.store.update_flow_track(
            self.flow["id"], "boss", profile_id=self.profile_id, scrape_run_id=run_id,
        )
        # 真实现场：抓取执行行已随 write_run 收口，只有 search 账本卡在 queued。
        self.store.update_screening_run(run_id, status="succeeded")
        ctx = SimpleNamespace(
            store=self.store,
            flow_service=FlowService(self.store, platform_enabled=lambda _platform: True),
        )
        sync_flow_track_after_scrape(ctx, run_id, "done")
        self.assertEqual(self.store.get_search_run(run_id)["status"], "succeeded")
        # 重复收口必须幂等：状态机不允许 succeeded→succeeded。
        sync_flow_track_after_scrape(ctx, run_id, "done")
        self.assertEqual(self.store.get_search_run(run_id)["status"], "succeeded")
        response = self._abandon()
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["flow"]["status"], "stopped")

    def test_half_success_failed_flow_keeps_done_track_and_results(self):
        run_id = self.store.save_pipeline_result(
            {"ok": True, "jobs": [{"platform_job_id": "b1", "title": "岗位", "verdict": "match"}],
             "dropped": [], "total_scraped": 1, "total_kept": 1},
            {"platform": "boss"},
            profile_id=self.profile_id,
        )
        self.store.update_flow_track(
            self.flow["id"], "boss", profile_id=self.profile_id,
            status="done", stage="complete", result_run_id=run_id,
        )
        self.store.update_flow_track(
            self.flow["id"], "zhilian", profile_id=self.profile_id,
            status="failed", stage="screen", error_code="ai_failed",
        )
        response = self._abandon()
        self.assertEqual(response.status_code, 200)
        flow = response.get_json()["flow"]
        self.assertEqual(flow["status"], "stopped")
        statuses = {item["platform"]: item for item in flow["tracks"]}
        self.assertEqual(statuses["boss"]["status"], "done")
        self.assertEqual(statuses["boss"]["result_run_id"], run_id)
        self.assertEqual(statuses["zhilian"]["status"], "cancelled")
        self.assertEqual(statuses["zhilian"]["error_code"], "user_cancelled")
        self.assertIsNotNone(self.store.get_screening_run(run_id))

    def test_done_and_stopped_are_idempotent(self):
        for platform in ("boss", "zhilian", "zhitong", "qiancheng", "liepin"):
            self.store.update_flow_track(
                self.flow["id"], platform, profile_id=self.profile_id,
                status="done", stage="complete",
            )
        before = self.store.get_flow(self.flow["id"])
        response = self._abandon()
        self.assertEqual(response.status_code, 200)
        after = self.store.get_flow(self.flow["id"])
        self.assertEqual(after["status"], "done")
        self.assertEqual(after, before)

        other = self.store.create_flow(
            profile_id=self.profile_id,
            selection="boss",
            start_key="stopped-flow",
            confirmed_filters={"boss": {}},
        )
        self.store.update_flow_track(
            other["id"], "boss", profile_id=self.profile_id, status="stopped"
        )
        stopped_before = self.store.get_flow(other["id"])
        response = self.client.post(
            f"/api/flows/{other['id']}/abandon", json={"profile_id": self.profile_id}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.store.get_flow(other["id"]), stopped_before)

    def test_validation_ownership_and_auth(self):
        self.assertEqual(
            self.client.post(f"/api/flows/{self.flow['id']}/abandon", json={}).status_code,
            422,
        )
        foreign = self.client.post(
            f"/api/flows/{self.flow['id']}/abandon", json={"profile_id": self.other_profile}
        )
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(foreign.get_json()["error_code"], "flow_not_found")
        self.assertEqual(
            self.client.post(
                f"/api/flows/{self.flow['id']}/abandon",
                data="not-json",
                content_type="application/json",
            ).status_code,
            422,
        )
        with self.assertRaises(FlowHasActiveTasksError):
            abandon_unfinished_flow(
                self.store,
                self.flow["id"],
                self.profile_id,
                has_active_tasks=lambda _flow_id: True,
            )

        root = pathlib.Path(self.temp.name) / "app"
        app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "RESULT_DIR": str(root / "results"),
            "DB_PATH": str(root / "state" / "webui.db"),
        })
        unauthorized = app.test_client().post(
            f"/api/flows/{self.flow['id']}/abandon", json={"profile_id": self.profile_id}
        )
        self.assertEqual(unauthorized.status_code, 403)
        self.assertEqual(unauthorized.get_json(), {"error": "缺少有效的本地会话令牌"})


if __name__ == "__main__":
    unittest.main()
