import pathlib
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from flask import Flask

from webui.app import create_app
from webui.flow_api import register_flow_routes
from webui.latest_round import resolve_latest_round, resolve_latest_real_flow
from webui.platform_specs import platform_keys
from webui.result_history import ResultHistoryService
from webui.store import TaskStore


def save_snapshot(store, profile_id, platform="boss", *, jobs=1, status="done"):
    result = {
        "ok": True,
        "jobs": [
            {
                "platform": platform,
                "platform_job_id": f"{platform}-{status}-{i}",
                "job_id": f"{platform}-{status}-{i}",
                "title": "后端工程师",
                "verdict": "match",
            }
            for i in range(jobs)
        ],
        "dropped": [],
        "total_scraped": jobs,
        "total_kept": jobs,
        "total_matched": jobs,
        "total_dropped": 0,
    }
    return store.save_pipeline_result(
        result,
        {"platform": platform},
        status=status,
        profile_id=profile_id,
    )


def set_created_at(store, table, row_id, value):
    with store._connection() as conn:
        conn.execute(
            f"UPDATE {table} SET created_at = ?, updated_at = ? WHERE id = ?",
            (value, value, row_id),
        )


def set_track_status(store, flow_id, platform, status):
    with store._connection() as conn:
        conn.execute(
            "UPDATE flow_tracks SET status = ? WHERE flow_id = ? AND platform = ?",
            (status, flow_id, platform),
        )


def archive_run(store, run_id):
    with store._connection() as conn:
        conn.execute(
            "UPDATE screening_runs SET archived_at = ? WHERE id = ?",
            ("2026-12-20T00:00:00Z", run_id),
        )


def create_flow(store, profile_id, selection="all", start_key="k1"):
    filters = {platform: {} for platform in platform_keys()}
    return store.create_flow(
        profile_id=profile_id,
        selection=selection,
        start_key=start_key,
        confirmed_filters=filters,
    )


def finish_flow(store, flow, run_ids=None):
    run_ids = run_ids or {}
    for track in flow["tracks"]:
        platform = track["platform"]
        store.update_flow_track(
            flow["id"],
            platform,
            profile_id=flow["profile_id"],
            status="done",
            stage="complete",
            result_run_id=run_ids.get(platform),
        )


class LatestRoundTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="latest-round-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = self.store.create_profile("最新轮画像")["id"]
        self.service = ResultHistoryService(self.store)

    def tearDown(self):
        self.temp.cleanup()

    def _completed_aggregate(self, prefix="a"):
        boss = save_snapshot(self.store, self.profile_id, "boss")
        zhilian = save_snapshot(self.store, self.profile_id, "zhilian")
        flow = create_flow(self.store, self.profile_id, "all", f"{prefix}-flow")
        finish_flow(self.store, flow, {"boss": boss, "zhilian": zhilian})
        return flow, {"boss": boss, "zhilian": zhilian}

    def test_head_only_active_including_half_success_and_failed_then_stopped_falls_back_to_completed(self):
        first, _ = self._completed_aggregate("a")
        set_created_at(self.store, "flows", first["id"], "2026-12-01T00:00:00Z")
        failed = create_flow(self.store, self.profile_id, "all", "b-flow")
        self.store.update_flow_track(
            failed["id"], "boss", profile_id=self.profile_id, status="done", stage="complete"
        )
        self.store.update_flow_track(
            failed["id"], "zhilian", profile_id=self.profile_id, status="failed", stage="screen"
        )
        self.store.update_flow_track(
            failed["id"], "zhitong", profile_id=self.profile_id, status="failed", stage="screen"
        )
        self.store.update_flow_track(
            failed["id"], "qiancheng", profile_id=self.profile_id, status="failed", stage="screen"
        )
        self.store.update_flow_track(
            failed["id"], "liepin", profile_id=self.profile_id, status="failed", stage="screen"
        )
        set_created_at(self.store, "flows", failed["id"], "2026-12-02T00:00:00Z")
        descriptor = resolve_latest_round(self.store, self.profile_id)
        self.assertEqual(descriptor["state"], "active")
        self.assertEqual(descriptor["flow_id"], failed["id"])
        self.assertEqual(descriptor["status"], "failed")

        stopped = create_flow(self.store, self.profile_id, "boss", "c-flow")
        set_created_at(self.store, "flows", stopped["id"], "2026-12-03T00:00:00Z")
        self.store.abandon_flow(stopped["id"], self.profile_id)
        descriptor = resolve_latest_round(self.store, self.profile_id)
        self.assertEqual(descriptor["state"], "completed")
        self.assertEqual(descriptor["flow_id"], first["id"])

    def test_paused_interrupted_queued_active_displaces_previous_completed(self):
        first, _ = self._completed_aggregate("a")
        set_created_at(self.store, "flows", first["id"], "2026-12-01T00:00:00Z")
        for index, status in enumerate(("queued", "paused", "interrupted", "running", "failed"), start=2):
            flow = create_flow(self.store, self.profile_id, "boss", f"b-{status}")
            if status != "queued":
                set_track_status(self.store, flow["id"], "boss", status)
            set_created_at(self.store, "flows", flow["id"], f"2026-12-{index:02d}T00:00:00Z")
            descriptor = resolve_latest_round(self.store, self.profile_id)
            self.assertEqual((descriptor["state"], descriptor["flow_id"]), ("active", flow["id"]))
            self.store.abandon_flow(flow["id"], self.profile_id)

    def test_completed_archived_latest_and_zero_job_real_flow(self):
        empty_run = save_snapshot(self.store, self.profile_id, "all", jobs=0)
        flow = create_flow(self.store, self.profile_id, "boss", "zero-flow")
        finish_flow(self.store, flow, {"boss": empty_run})
        archive_run(self.store, empty_run)
        set_created_at(self.store, "flows", flow["id"], "2026-12-05T00:00:00Z")
        set_created_at(self.store, "screening_runs", empty_run, "2026-12-05T00:00:00Z")
        descriptor = resolve_latest_round(self.store, self.profile_id)
        self.assertEqual(descriptor["state"], "completed")
        self.assertEqual(descriptor["flow_id"], flow["id"])
        self.assertEqual(descriptor["result_run_ids"], {"boss": empty_run})
        self.assertTrue(descriptor["archived"])

    def test_legacy_requires_strict_profile_history_and_platform_filter_does_not_mislead_is_latest(self):
        old_boss = save_snapshot(self.store, self.profile_id, "boss")
        set_created_at(self.store, "screening_runs", old_boss, "2026-12-01T00:00:00Z")
        legacy = save_snapshot(self.store, self.profile_id, "zhilian")
        set_created_at(self.store, "screening_runs", legacy, "2026-12-02T00:00:00Z")
        descriptor = resolve_latest_round(self.store, self.profile_id)
        self.assertEqual(descriptor["state"], "completed")
        self.assertEqual(descriptor["flow_id"], legacy)
        self.assertTrue(descriptor["legacy"])
        self.assertEqual(descriptor["selection"], "zhilian")
        self.assertEqual(descriptor["result_run_ids"], {"zhilian": legacy})
        boss_rows = self.service.list_history("boss", self.profile_id)
        self.assertEqual([item["run_id"] for item in boss_rows], [old_boss])
        self.assertFalse(boss_rows[0]["is_latest"])
        all_rows = self.service.list_history(profile_id=self.profile_id)
        self.assertEqual({row["run_id"]: row["is_latest"] for row in all_rows}, {legacy: True, old_boss: False})

    def test_global_legacy_is_excluded_from_latest(self):
        global_run = save_snapshot(self.store, None, "boss")
        set_created_at(self.store, "screening_runs", global_run, "2026-12-09T00:00:00Z")
        descriptor = resolve_latest_round(self.store, self.profile_id)
        self.assertEqual(descriptor["state"], "empty")
        self.assertIsNone(descriptor["flow_id"])

    def test_legacy_bound_to_real_flow_is_deduplicated_and_archived_is_informational(self):
        run = save_snapshot(self.store, self.profile_id, "boss")
        set_created_at(self.store, "screening_runs", run, "2026-12-06T00:00:00Z")
        flow = create_flow(self.store, self.profile_id, "boss", "bound")
        finish_flow(self.store, flow, {"boss": run})
        set_created_at(self.store, "flows", flow["id"], "2026-12-06T00:00:00Z")
        archive_run(self.store, run)
        descriptor = resolve_latest_round(self.store, self.profile_id)
        self.assertFalse(descriptor["legacy"])
        self.assertEqual(descriptor["flow_id"], flow["id"])
        self.assertTrue(descriptor["archived"])
        self.assertEqual(resolve_latest_real_flow(self.store, self.profile_id)["id"], flow["id"])

    def test_active_makes_all_is_latest_false_and_default_profile_keeps_legacy_behavior(self):
        run = save_snapshot(self.store, self.profile_id, "boss")
        set_created_at(self.store, "screening_runs", run, "2026-12-07T00:00:00Z")
        flow = create_flow(self.store, self.profile_id, "boss", "running")
        set_created_at(self.store, "flows", flow["id"], "2026-12-08T00:00:00Z")
        rows = self.service.list_history(profile_id=self.profile_id)
        self.assertEqual([row["is_latest"] for row in rows], [False])
        default_rows = self.service.list_history("boss")
        self.assertTrue(default_rows[0]["is_latest"])

    def test_flow_current_uses_latest_resolver_and_returns_null_for_legacy(self):
        first, _ = self._completed_aggregate("a")
        set_created_at(self.store, "flows", first["id"], "2026-12-01T00:00:00Z")
        with self.store._connection() as conn:
            conn.execute(
                "UPDATE flows SET updated_at = ? WHERE id = ?",
                ("2026-12-19T00:00:00Z", first["id"]),
            )
        app = Flask(__name__)
        register_flow_routes(app, SimpleNamespace(store=self.store, flow_service=None))
        client = app.test_client()
        legacy = save_snapshot(self.store, self.profile_id, "zhilian")
        set_created_at(self.store, "screening_runs", legacy, "2026-12-18T00:00:00Z")
        response = client.get(f"/api/flows/current?profile_id={self.profile_id}")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.get_json()["flow"])
        newer = create_flow(self.store, self.profile_id, "boss", "newer")
        set_created_at(self.store, "flows", newer["id"], "2026-12-20T00:00:00Z")
        response = client.get(f"/api/flows/current?profile_id={self.profile_id}")
        self.assertEqual(response.get_json()["flow"]["id"], newer["id"])


class LatestRoundApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="latest-round-api-")
        root = pathlib.Path(self.temp.name)
        self.app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "RESULT_DIR": str(root / "results"),
            "DB_PATH": str(root / "state" / "webui.db"),
        })
        self.store = self.app.config["TASK_STORE"]
        self.profile_id = self.store.create_profile("接口画像")["id"]
        self.authorized = self.app.test_client()
        token = self.authorized.get("/api/session").get_json()["token"]
        self.authorized.environ_base["HTTP_X_BOSS_TOKEN"] = token

    def tearDown(self):
        self.temp.cleanup()

    def test_auth_422_404_500_and_success(self):
        unauth = self.app.test_client()
        denied = unauth.get(f"/api/result-history/latest-round?profile_id={self.profile_id}")
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.get_json(), {"error": "缺少有效的本地会话令牌"})
        self.assertEqual(
            self.authorized.get("/api/result-history/latest-round").status_code, 422
        )
        self.assertEqual(
            self.authorized.get("/api/result-history/latest-round?profile_id=missing").status_code,
            404,
        )
        success = self.authorized.get(
            f"/api/result-history/latest-round?profile_id={self.profile_id}"
        )
        self.assertEqual(success.status_code, 200)
        self.assertEqual(success.get_json()["latest_round"]["state"], "empty")
        with mock.patch.object(self.store, "list_history_rounds", side_effect=RuntimeError("boom")):
            failed = self.authorized.get(
                f"/api/result-history/latest-round?profile_id={self.profile_id}"
            )
        self.assertEqual(failed.status_code, 500)
        self.assertEqual(failed.get_json()["error_code"], "persistence_failed")


if __name__ == "__main__":
    unittest.main()
