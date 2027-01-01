"""Spec 053 按契约归并的复审正本（原轮次复审文件合并，断言指纹守恒）。"""

from __future__ import annotations

import pathlib
import tempfile
import threading
from types import SimpleNamespace
from unittest import mock
from webui.execution_config import ExecutionConfigSnapshot, FrozenTaskScope
from webui.flow_service import FlowService
from webui.flow_task_state import FlowStateClosureError
from webui.runners.ai_screen_task import run_ai_screen_task
from webui.runners.pipeline_task import _sync_flow_track_after_scrape
from webui.store import TaskStore
import subprocess
import unittest
from webui.app import create_app
import sqlite3
from webui.flow_task_state import close_flow_task_state
from webui.store_flow import FlowConflictError
from concurrent.futures import Future
from webui.flow_service import FlowConflictError, FlowService
from webui.flow_future import attach_ai_future_failure, attach_scrape_future_failure
from webui.runners.pipeline_task import _durable_pause_guard
from flask import Flask
from webui.flow_service import submit_platform_task
from webui.task_pause_support import pause_with_mode


class _Lane:
    def __init__(self):
        self.calls = []

    def submit(self, platform, fn, *args, **kwargs):
        self.calls.append((platform, fn, args, kwargs))
        future = Future()
        future.set_result(None)
        return future


class B096FinalWorkerReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="b096-final-worker-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "final-worker-profile"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'final', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )

    def tearDown(self):
        self.temp.cleanup()

    def _context(self, *, jobs=None, integrity="succeeded"):
        flow = self.store.create_flow(
            profile_id=self.profile_id,
            selection="boss",
            start_key=f"final-worker-{integrity}-{len(jobs or [])}",
            confirmed_filters={"boss": {}},
        )
        track = flow["tracks"][0]
        scrape_id = f"{flow['id']}-scrape"
        ai_id = f"{flow['id']}-ai"
        config = ExecutionConfigSnapshot({
            "inter_combo_delay": 0,
            "detail_batch_size": 1,
            "detail_interval": 0,
            "detail_reset_every": 1,
            "detail_batch_cooldown": 0,
            "detail_tab_pool_size": 1,
            "screen_batch_size": 1,
            "screen_concurrency": 1,
            "match_batch_size": 1,
            "match_concurrency": 1,
        })
        scope = FrozenTaskScope(
            keywords=["Python"], scope_kind="cities", cities=["上海"],
            pages_per_combination=1, combination_count=1, planned_pages=1,
            task_size="small", platform="boss",
        )
        params = {
            "platform": "boss", "flow_id": flow["id"],
            "track_id": track["id"], "execution_config": config.to_dict(),
            "frozen_scope": scope.to_dict(),
        }
        self.store.create_screening_run(
            scrape_id, profile_id=self.profile_id, execution_params=params,
        )
        self.store.create_scrape_search_run(
            scrape_id, self.profile_id, platform="boss", flow_id=flow["id"],
            track_id=track["id"],
        )
        self.store.claim_flow_track_submission(
            flow["id"], "boss", profile_id=self.profile_id,
        )
        self.store.bind_flow_track_runs(
            flow["id"], "boss", profile_id=self.profile_id,
            scrape_run_id=scrape_id,
        )
        self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id,
            status="running", stage="scrape",
        )
        self.store.update_screening_run(scrape_id, status="succeeded")
        jobs = [dict(job) for job in (jobs or [])]
        tasks = {
            scrape_id: {
                "kind": "scrape", "status": "done", "platform": "boss",
                "profile_id": self.profile_id, "result": {
                    "ok": True, "jobs": jobs, "dropped": [],
                    "total_scraped": len(jobs), "combinations": 1,
                },
            },
            ai_id: {
                "kind": "ai_screen", "status": "queued", "platform": "boss",
                "profile_id": self.profile_id, "source_task_id": scrape_id,
                "logs": [], "progress": {}, "error": "",
                "stop_event": threading.Event(),
            },
        }
        app = SimpleNamespace(config={"RESULT_DIR": self.temp.name})
        ctx = SimpleNamespace(
            app=app, store=self.store, flow_service=FlowService(self.store),
            tasks=tasks, lock=threading.RLock(), operational_errors=(Exception,),
            backend_version="test", event_stage_names={}, screen_stage_messages={},
            activate_task_browser=lambda _task_id: None,
            is_user_finished=lambda _task_id: False,
            account_for_run=lambda *_args: "a",
            ensure_scrape_source=lambda _task_id: tasks[scrape_id],
            write_run=lambda run_id, **kwargs: self.store.update_screening_run(run_id, **kwargs),
            clear_auto_screen=lambda _task_id: None,
            schedule_pipeline_task_cleanup=lambda _task_id: None,
            release_worker_resume_claims=lambda _task: None,
            remove_jd_checkpoint=lambda _path: None,
            jd_checkpoint_path=lambda _result_dir, _task_id: str(pathlib.Path(self.temp.name) / "jd.json"),
            load_jd_checkpoint=lambda _path: {},
            save_jd_checkpoint=lambda _path, _value: None,
            screen_overall_percent=lambda _stage, _current, _total: 0,
            msg_user_finished="已结束",
            msg_user_stopped_screen="已停止",
        )
        self.store.get_ai_settings = lambda: {"endpoint_url": "https://ai.test", "model": "test"}
        self.store.get_credential_ref = lambda: None
        self.store.finalize_run_status = lambda _run_id: "succeeded"
        self.store.get_whitebox_run = lambda *_args: None
        return ctx, flow, scrape_id, ai_id

    def _patch_worker_stages(self, *, integrity="succeeded"):
        job = {"job_id": "job-1", "platform_job_id": "job-1", "title": "Python"}

        def rough(*_args, **_kwargs):
            return ([dict(job)], []) if integrity != "empty" else ([], [])

        def jd(_ctx, _task_id, enriched, *_args, **_kwargs):
            for item in enriched:
                item["jd"] = "负责 Python 开发"
            return ({item["job_id"]: item.get("jd", "") for item in enriched}, [])

        def fine(_ctx, _task_id, enriched, *_args, **_kwargs):
            for item in enriched:
                item["verdict"] = "match"
            return len(enriched)

        fake_whitebox = mock.MagicMock()
        fake_whitebox.begin.return_value = SimpleNamespace(id="wb-final")
        fake_whitebox.finalize.return_value = {
            "conclusion": integrity,
            "evidence_complete": integrity in {"succeeded", "empty"},
            "primary_code": "whitebox_incomplete" if integrity not in {"succeeded", "empty"} else "",
            "primary_reason": "AI 白箱证据不足" if integrity not in {"succeeded", "empty"} else "",
        }
        return mock.patch.multiple(
            "webui.runners.ai_screen_task",
            run_rough_stage=rough,
            run_jd_stage=jd,
            run_fine_stage=fine,
        ), mock.patch("webui.whitebox.WhiteboxService", return_value=fake_whitebox), mock.patch(
            "webui.ai.is_ai_available", return_value=True,
        )

    def test_result_binding_failure_closes_track_and_propagates_safe_error(self):
        ctx, flow, scrape_id, ai_id = self._context(jobs=[{"job_id": "job-1"}])
        stage_patch, whitebox_patch, ai_patch = self._patch_worker_stages()
        with stage_patch, whitebox_patch, ai_patch, mock.patch(
            "webui.result_rounds.save_finished_round", return_value="snapshot-1",
        ), mock.patch.object(
            ctx.flow_service, "mark_result_ready", side_effect=RuntimeError("db failure"),
        ), self.assertRaises(FlowStateClosureError):
            run_ai_screen_task(ctx, ai_id, {}, "profile", scrape_id)
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "failed")
        self.assertIsNone(track["result_run_id"])

    def test_same_run_resume_reopens_paused_evidence_and_keeps_audit(self):
        from webui.whitebox import WhiteboxService

        ctx, _flow, scrape_id, ai_id = self._context(jobs=[{"job_id": "job-1"}])
        self.store.get_whitebox_run = TaskStore.get_whitebox_run.__get__(self.store)
        self.store.create_screening_run(ai_id, profile_id=self.profile_id)
        self.store.update_screening_run(ai_id, status="running")
        plan = {
            "stages": ["ai_rough", "jd_detail", "ai_fine"],
            "units": [
                {"unit_key": stage, "unit_kind": "ai_stage", "stage": stage, "required": True}
                for stage in ("ai_rough", "jd_detail", "ai_fine")
            ],
        }
        service = WhiteboxService(self.store)
        ref = service.begin("screening", ai_id, plan, parent_owner_id=scrape_id)
        service.record(ref, {
            "idempotency_key": "pause-before-resume", "event_type": "unit_incomplete",
            "occurred_at": "2026-10-02", "required_evidence": True,
            "stage": "ai_screen", "unit_kind": "ai_stage", "unit_key": "ai_fine",
            "payload": {"stop_reason": "user_paused"},
        })
        service.finalize(ref, lifecycle_end="operator_stop")
        observed = []

        def observe_resumed_evidence(*_args, **_kwargs):
            observed.append(self.store.get_whitebox_run("screening", ai_id))
            return None

        with mock.patch("webui.ai.is_ai_available", return_value=True), mock.patch(
            "webui.runners.ai_screen_task.run_rough_stage", side_effect=observe_resumed_evidence,
        ):
            run_ai_screen_task(ctx, ai_id, {}, "profile", scrape_id, resume_from_run_id=ai_id)
        self.assertEqual(len(observed), 1)
        self.assertEqual(observed[0]["lifecycle_status"], "running")
        self.assertIsNone(observed[0]["conclusion"])
        events = self.store.list_whitebox_events(ref.id)
        self.assertTrue(any(event["idempotency_key"] == "pause-before-resume" for event in events))

    def test_zero_jobs_closes_track_instead_of_leaving_running(self):
        ctx, flow, scrape_id, ai_id = self._context(jobs=[{"job_id": "job-1"}], integrity="empty")
        stage_patch, whitebox_patch, ai_patch = self._patch_worker_stages(integrity="empty")
        with stage_patch, whitebox_patch, ai_patch, mock.patch(
            "webui.result_rounds.save_finished_round", return_value=None,
        ):
            run_ai_screen_task(ctx, ai_id, {}, "profile", scrape_id)
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "failed")

    def test_unverifiable_ai_publishes_reviewable_result_instead_of_failing_track(self):
        ctx, flow, scrape_id, ai_id = self._context(jobs=[{"job_id": "job-1"}], integrity="unverifiable")
        stage_patch, whitebox_patch, ai_patch = self._patch_worker_stages(integrity="unverifiable")
        with stage_patch, whitebox_patch, ai_patch:
            run_ai_screen_task(ctx, ai_id, {}, "profile", scrape_id)
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "done")
        self.assertTrue(track["result_run_id"])
        result = self.store.load_latest_pipeline_result(track["result_run_id"])
        self.assertIsNotNone(result)
        self.assertTrue(result["result"]["jobs"])

    def test_failed_ai_with_jobs_saves_result_round_but_keeps_track_failed(self):
        ctx, flow, scrape_id, ai_id = self._context(jobs=[{"job_id": "job-1"}], integrity="failed")
        stage_patch, whitebox_patch, ai_patch = self._patch_worker_stages(integrity="failed")
        with stage_patch, whitebox_patch, ai_patch:
            run_ai_screen_task(ctx, ai_id, {}, "profile", scrape_id)
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        # B-04 / SC-004: the failure fact stays on the Track, the judged jobs stay
        # publishable through the bound result round.
        self.assertEqual(track["status"], "failed")
        self.assertTrue(track["result_run_id"])
        saved = self.store.load_latest_pipeline_result(track["result_run_id"])
        self.assertIsNotNone(saved)
        self.assertTrue(saved["result"]["jobs"])
        projection = self.store.get_flow_results(flow["id"], profile_id=self.profile_id)
        boss = next(item for item in projection["tracks"] if item["platform"] == "boss")
        self.assertEqual(boss["result_status"], "partial")
        self.assertEqual(boss["message"], "")

    def test_failed_ai_with_zero_jobs_uses_flow_result_empty(self):
        ctx, flow, scrape_id, ai_id = self._context(jobs=[{"job_id": "job-1"}], integrity="failed")
        stage_patch, whitebox_patch, ai_patch = self._patch_worker_stages(integrity="failed")
        with stage_patch, whitebox_patch, ai_patch, mock.patch(
            "webui.result_rounds.save_finished_round", return_value=None,
        ):
            run_ai_screen_task(ctx, ai_id, {}, "profile", scrape_id)
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "failed")
        self.assertIsNone(track["result_run_id"])
        self.assertEqual(track["error_code"], "flow_result_empty")

    def test_scrape_double_closure_failure_is_observable(self):
        class Marker:
            def mark_scrape_complete(self, **_kwargs):
                raise RuntimeError("marker failure")

            def fail_track(self, **_kwargs):
                raise RuntimeError("compensation failure")

        class Store:
            def get_screening_run(self, _task_id):
                return {
                    "execution_params": {"flow_id": "flow-1", "platform": "boss"},
                    "platform": "boss",
                    "profile_id": "profile-1",
                }

        ctx = SimpleNamespace(store=Store(), flow_service=Marker())
        with self.assertRaises(FlowStateClosureError):
            _sync_flow_track_after_scrape(ctx, "scrape-1", "done")


class B096QualityRound4Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="b096-quality-round4-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "round4-profile"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'round4', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )

    def tearDown(self):
        self.temp.cleanup()

    def _activation_context(self, flow, scrape_id, ai_id, error_code):
        tasks = {
            ai_id: {
                "kind": "ai_screen", "status": "queued", "platform": "boss",
                "source_task_id": scrape_id, "error": "",
            },
        }
        def _activation(_run_id):
            error = RuntimeError("browser activation failure")
            error.error_code = error_code
            raise error
        return SimpleNamespace(
            store=self.store,
            tasks=tasks,
            lock=threading.RLock(),
            flow_service=FlowService(self.store),
            is_user_finished=lambda _run_id: False,
            activate_task_browser=_activation,
            write_run=lambda run_id, **kwargs: self.store.update_screening_run(run_id, **kwargs),
            clear_auto_screen=lambda _run_id: None,
            schedule_pipeline_task_cleanup=lambda _run_id: None,
            release_worker_resume_claims=lambda _task: None,
            operational_errors=(Exception,),
        ), tasks

    def _seed_flow_runs(self, *, error_code="source_cdp_unavailable"):
        flow = self.store.create_flow(
            profile_id=self.profile_id,
            selection="boss",
            start_key=f"round4-{error_code}",
            confirmed_filters={"boss": {}},
        )
        track = flow["tracks"][0]
        scrape_id = f"{flow['id']}-scrape"
        ai_id = f"{flow['id']}-ai"
        self.store.create_screening_run(
            scrape_id,
            profile_id=self.profile_id,
            execution_params={
                "platform": "boss",
                "flow_id": flow["id"],
                "track_id": track["id"],
            },
        )
        self.store.create_scrape_search_run(
            scrape_id,
            self.profile_id,
            platform="boss",
            flow_id=flow["id"],
            track_id=track["id"],
        )
        self.store.create_screening_run(
            ai_id,
            profile_id=self.profile_id,
            execution_params={
                "platform": "boss",
                "flow_id": flow["id"],
                "track_id": track["id"],
                "scrape_task_id": scrape_id,
            },
        )
        self.store.claim_flow_track_submission(
            flow["id"], "boss", profile_id=self.profile_id,
        )
        self.store.bind_flow_track_runs(
            flow["id"], "boss", profile_id=self.profile_id,
            scrape_run_id=scrape_id, screen_run_id=ai_id,
        )
        self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id,
            status="running", stage="ai", screen_run_id=ai_id,
        )
        self.store.update_screening_run(scrape_id, status="running")
        self.store.update_screening_run(ai_id, status="running", current_stage="ai_rough")
        return flow, scrape_id, ai_id, error_code

    def test_recoverable_activation_closes_every_flow_row_as_paused(self):
        flow, scrape_id, ai_id, code = self._seed_flow_runs()
        ctx, tasks = self._activation_context(flow, scrape_id, ai_id, code)
        run_ai_screen_task(ctx, ai_id, {}, "", scrape_id)
        self.assertEqual(tasks[ai_id]["status"], "paused")
        self.assertEqual(self.store.get_screening_run(ai_id)["status"], "paused")
        self.assertEqual(self.store.get_screening_run(scrape_id)["status"], "paused")
        self.assertEqual(self.store.get_search_run(scrape_id)["status"], "paused")
        self.assertEqual(
            self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]["status"],
            "paused",
        )

    def test_nonrecoverable_activation_closes_every_flow_row_as_failed(self):
        flow, scrape_id, ai_id, code = self._seed_flow_runs(error_code="internal_error")
        ctx, tasks = self._activation_context(flow, scrape_id, ai_id, code)
        run_ai_screen_task(ctx, ai_id, {}, "", scrape_id)
        self.assertEqual(tasks[ai_id]["status"], "failed")
        self.assertEqual(self.store.get_screening_run(ai_id)["status"], "failed")
        self.assertEqual(self.store.get_screening_run(scrape_id)["status"], "failed")
        self.assertEqual(self.store.get_search_run(scrape_id)["status"], "failed")
        self.assertEqual(
            self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]["status"],
            "failed",
        )

    def test_flow_api_rejects_pause_when_track_task_is_finalizing(self):
        app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "DB_PATH": str(pathlib.Path(self.temp.name) / "api" / "webui.db"),
            "RESULT_DIR": str(pathlib.Path(self.temp.name) / "results"),
        })
        client = app.test_client()
        token = client.get("/api/session").get_json()["token"]
        client.environ_base["HTTP_X_BOSS_TOKEN"] = token
        store = app.config["TASK_STORE"]
        with store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES ('api-round4-profile', 'round4', '{}', '{}', '2026-01-01', '2026-01-01')",
            )
        create = client.post(
            "/api/flows",
            json={
                "profile_id": "api-round4-profile",
                "selection": "boss",
                "confirmed": {"boss": True},
                "filters": {"boss": {}},
                "start_key": "api-round4-flow",
            },
        )
        self.assertIn(create.status_code, (200, 201), create.get_json())
        flow = create.get_json()["flow"]
        track = flow["tracks"][0]
        store.claim_flow_track_submission(
            flow["id"], "boss", profile_id="api-round4-profile",
        )
        store.update_flow_track(
            flow["id"], "boss", profile_id="api-round4-profile",
            status="running", stage="scrape",
        )
        scrape_id = f"{flow['id']}-scrape"
        store.create_screening_run(
            scrape_id,
            profile_id="api-round4-profile",
            execution_params={
                "platform": "boss", "flow_id": flow["id"], "track_id": track["id"],
            },
        )
        store.bind_flow_track_runs(
            flow["id"], "boss", profile_id="api-round4-profile",
            scrape_run_id=scrape_id,
        )
        ctx = app.config["PIPELINE_CONTEXT"]
        with ctx.lock:
            ctx.tasks[scrape_id] = {"status": "running", "finalizing": True}
        response = client.post(
            f"/api/flows/{flow['id']}/tracks/boss/pause?profile_id=api-round4-profile",
        )
        self.assertEqual(response.status_code, 409, response.get_json())
        self.assertEqual(response.get_json()["error_code"], "flow_conflict")
        self.assertEqual(
            store.get_flow(flow["id"], profile_id="api-round4-profile")["tracks"][0]["status"],
            "running",
        )


class B096ReviewRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="b096-review-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "review-profile"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'review', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )

    def tearDown(self):
        self.temp.cleanup()

    def _flow(self, selection="all", key="review-flow"):
        return self.store.create_flow(
            profile_id=self.profile_id,
            selection=selection,
            start_key=key,
            confirmed_filters={platform: {} for platform in ("boss", "zhilian") if selection == "all" or platform == selection},
        )

    def test_track_claim_allows_one_external_submission_under_race(self):
        flow = self._flow()
        barrier = threading.Barrier(2)
        outcomes = []

        def claim():
            barrier.wait(timeout=2)
            try:
                claimed = self.store.claim_flow_track_submission(
                    flow["id"], "boss", profile_id=self.profile_id,
                )
                outcomes.append(("claimed", claimed["id"]))
            except FlowConflictError:
                outcomes.append(("conflict", None))

        threads = [threading.Thread(target=claim) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=3)
        self.assertEqual([item[0] for item in outcomes].count("claimed"), 1)
        self.assertEqual([item[0] for item in outcomes].count("conflict"), 1)

    def test_terminal_track_cannot_be_resumed_or_paused_and_repeated_stop_is_idempotent(self):
        flow = self._flow(selection="boss", key="review-terminal")
        flow = self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id, status="running", stage="scrape",
        )
        flow = self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id, status="stopped", stage="scrape",
        )
        with self.assertRaises(FlowConflictError):
            self.store.update_flow_track(
                flow["id"], "boss", profile_id=self.profile_id, status="running",
            )
        service = FlowService(self.store)
        stopped = service.operate_track(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id, action="stop",
        )
        self.assertEqual(stopped["tracks"][0]["status"], "stopped")

    def test_completed_flow_remains_current_but_does_not_block_new_round(self):
        flow = self._flow(selection="boss", key="review-current")
        self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id, status="running", stage="scrape",
        )
        self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id, status="done", stage="complete",
        )
        current = self.store.get_current_flow(self.profile_id)
        self.assertEqual(current["id"], flow["id"])
        self.assertFalse(self.store.flow_has_active_tracks(self.profile_id))

    def test_run_binding_rejects_same_profile_run_owned_by_another_flow(self):
        first = self._flow(selection="boss", key="review-owner-1")
        self.store.update_flow_track(
            first["id"], "boss", profile_id=self.profile_id, status="running", stage="scrape",
        )
        self.store.update_flow_track(
            first["id"], "boss", profile_id=self.profile_id, status="done", stage="complete",
        )
        second = self._flow(selection="zhilian", key="review-owner-2")
        run = self.store.save_pipeline_result(
            {"platform": "boss", "jobs": [], "dropped": [], "total_scraped": 0},
            {"platform": "boss"}, profile_id=self.profile_id,
            execution_params={"platform": "boss", "flow_id": first["id"]},
        )
        with self.assertRaises(ValueError):
            self.store.bind_flow_track_runs(
                second["id"], "zhilian", profile_id=self.profile_id, result_run_id=run,
            )

    def test_legacy_scrape_in_screen_slot_is_migrated_before_ai_binding(self):
        flow = self._flow(selection="boss", key="review-legacy-ai")
        old_scrape = self.store.create_screening_run(
            "legacy-scrape", profile_id=self.profile_id,
            execution_params={"platform": "boss"},
        )
        ai_run = self.store.create_screening_run(
            "new-ai", profile_id=self.profile_id,
            execution_params={
                "platform": "boss", "flow_id": flow["id"],
                "track_id": flow["tracks"][0]["id"],
            },
        )
        self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id,
            status="running", stage="scrape", screen_run_id=old_scrape["id"],
        )
        updated = FlowService(self.store).begin_ai(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
            screen_run_id=ai_run["id"],
        )
        track = updated["tracks"][0]
        self.assertEqual(track["scrape_run_id"], old_scrape["id"])
        self.assertEqual(track["screen_run_id"], ai_run["id"])


class B096Round3ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="b096-round3-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "round3-profile"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'round3', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )

    def tearDown(self):
        self.temp.cleanup()

    def _flow(self, *, selection="boss", key="round3-flow"):
        return self.store.create_flow(
            profile_id=self.profile_id,
            selection=selection,
            start_key=key,
            confirmed_filters={
                platform: {}
                for platform in ("boss", "zhilian")
                if selection == "all" or platform == selection
            },
        )

    def test_flow_resume_submission_uses_platform_lane(self):
        flow = self._flow(key="round3-resume-lane")
        lane = _Lane()
        service = FlowService(self.store, platform_executor=lane)
        service.record_preflight_failure(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
            error_code="browser_busy", recoverable=True,
        )
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "paused")
        with self.assertRaises(FlowConflictError):
            service.operate_track(
                flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
                action="resume",
            )
        self.assertEqual(lane.calls, [])

    def test_running_track_preflight_retry_is_idempotent(self):
        flow = self._flow(key="round3-running-preflight")
        self.store.claim_flow_track_submission(
            flow["id"], "boss", profile_id=self.profile_id,
        )
        service = FlowService(self.store)
        service.record_preflight_failure(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
            error_code="account_pool_empty", recoverable=False,
        )
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "running")
        self.assertTrue(self.store.flow_has_active_tracks(self.profile_id))

    def test_finalizing_completion_guard_preserves_a_committed_pause(self):
        task = {"finalizing": True}
        ctx = SimpleNamespace(
            store=SimpleNamespace(
                get_screening_run=lambda _run_id: {"status": "paused"},
            ),
            operational_errors=(Exception,),
        )
        self.assertTrue(_durable_pause_guard(ctx, "round3-finalizing", task))

    def test_paused_no_run_snapshot_reclaims_through_normal_submit_boundary(self):
        flow = self._flow(key="round3-reclaim-paused")
        FlowService(self.store).save_track_submission_snapshot(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
            snapshot={"script_params": {"keyword": "Python", "city": ["全国"]}},
        )
        service = FlowService(self.store)
        service.record_preflight_failure(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
            error_code="browser_busy", recoverable=True,
        )
        service.validate_track_submission(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
        )
        claimed = service.claim_track_submission(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
        )
        self.assertEqual(claimed["tracks"][0]["status"], "running")

    def test_ai_future_failure_closes_task_run_and_track(self):
        flow = self._flow(key="round3-future-failure")
        track = flow["tracks"][0]
        parent_id = "round3-future-parent"
        ai_id = "round3-future-ai"
        execution = {
            "platform": "boss", "flow_id": flow["id"], "track_id": track["id"],
            "scrape_task_id": parent_id,
        }
        self.store.create_screening_run(
            parent_id,
            profile_id=self.profile_id,
            execution_params={
                "platform": "boss", "flow_id": flow["id"], "track_id": track["id"],
            },
        )
        self.store.create_screening_run(
            ai_id, profile_id=self.profile_id, execution_params=execution,
        )
        self.store.claim_flow_track_submission(
            flow["id"], "boss", profile_id=self.profile_id,
        )
        self.store.bind_flow_track_runs(
            flow["id"], "boss", profile_id=self.profile_id,
            scrape_run_id=parent_id, screen_run_id=ai_id,
        )
        self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id,
            status="running", stage="ai", screen_run_id=ai_id,
        )
        tasks = {ai_id: {"kind": "ai_screen", "status": "queued", "error": ""}}
        ctx = SimpleNamespace(
            store=self.store,
            tasks=tasks,
            lock=threading.RLock(),
            flow_service=FlowService(self.store),
            write_run=lambda run_id, **kwargs: self.store.update_screening_run(run_id, **kwargs),
            clear_auto_screen=lambda _run_id: None,
            schedule_pipeline_task_cleanup=lambda _run_id: None,
            release_worker_resume_claims=lambda _task: None,
        )
        future = Future()
        attach_ai_future_failure(
            future, ctx, task_id=ai_id, scrape_task_id=parent_id, platform="boss",
        )
        future.set_exception(RuntimeError("private platform detail"))
        self.assertEqual(tasks[ai_id]["status"], "failed")
        self.assertEqual(self.store.get_screening_run(ai_id)["status"], "failed")
        self.assertEqual(
            self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]["status"],
            "failed",
        )
