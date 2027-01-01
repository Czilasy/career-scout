"""Spec 053 按契约归并的复审正本（原轮次复审文件合并，断言指纹守恒）。"""

from __future__ import annotations

import json
import pathlib
import tempfile
import threading
from types import SimpleNamespace
from webui.ai_screen_api import enqueue_auto_screen_for_scrape
from webui.app import create_app
from webui.flow_service import FlowService, PlatformUnavailableError
from webui.runners.pipeline_task import _sync_flow_track_after_scrape
from webui.store_flow import FlowConflictError
from webui.store import TaskStore
import unittest
from webui.app_support import PlatformExecutionCapacity
from flask import Flask
from webui.flow_api import register_flow_routes
from webui.flow_service import FlowService


class _RejectingExecutor:
    def submit(self, *_args, **_kwargs):
        raise RuntimeError("executor rejected")


class B096Round2ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="b096-round2-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "round2-profile"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'round2', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )

    def tearDown(self):
        self.temp.cleanup()

    def _flow(self, selection="boss", key="round2-flow"):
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

    def _screen_run(
        self, run_id, flow_id=None, platform="boss", track_id=None,
        include_track=True,
    ):
        params = {"platform": platform}
        if flow_id is not None:
            params["flow_id"] = flow_id
            if include_track and track_id is None:
                try:
                    owner = self.store.get_flow(flow_id, profile_id=self.profile_id)
                except KeyError:
                    owner = None
                if owner is not None:
                    track_id = next(
                        (
                            item["id"] for item in owner["tracks"]
                            if item["platform"] == platform
                        ),
                        None,
                    )
        if track_id is not None:
            params["track_id"] = track_id
        return self.store.create_screening_run(
            run_id,
            profile_id=self.profile_id,
            execution_params=params,
        )

    def test_application_uses_one_lane_for_scrape_and_ai_but_keeps_platforms_parallel(self):
        app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "DB_PATH": str(pathlib.Path(self.temp.name) / "app" / "webui.db"),
            "RESULT_DIR": str(pathlib.Path(self.temp.name) / "app" / "results"),
        })
        self.assertIs(
            app.config["PLATFORM_EXECUTION_CAPACITY"],
            app.config["AI_PLATFORM_EXECUTION_CAPACITY"],
        )
        capacity = app.config["PLATFORM_EXECUTION_CAPACITY"]
        entered = {"scrape": threading.Event(), "boss_ai": threading.Event(), "zhilian_ai": threading.Event()}
        release = threading.Event()

        def scrape():
            entered["scrape"].set()
            self.assertTrue(release.wait(2))

        def boss_ai():
            entered["boss_ai"].set()

        def zhilian_ai():
            entered["zhilian_ai"].set()

        scrape_future = capacity.submit("boss", scrape)
        self.assertTrue(entered["scrape"].wait(2))
        boss_future = capacity.submit("boss", boss_ai)
        zhilian_future = capacity.submit("zhilian", zhilian_ai)
        self.assertTrue(entered["zhilian_ai"].wait(2))
        self.assertFalse(entered["boss_ai"].is_set())
        release.set()
        scrape_future.result(timeout=2)
        boss_future.result(timeout=2)
        zhilian_future.result(timeout=2)
        self.assertTrue(entered["boss_ai"].is_set())
        capacity.shutdown(wait=True)

    def test_begin_ai_claim_race_has_one_winner_and_no_unbound_loser_run(self):
        flow = self._flow()
        runs = [
            self._screen_run(f"round2-ai-{index}", flow["id"])["id"]
            for index in (1, 2)
        ]
        service = FlowService(self.store)
        barrier = threading.Barrier(2)
        outcomes = []

        def claim(run_id):
            barrier.wait(timeout=2)
            try:
                service.begin_ai(
                    flow_id=flow["id"], platform="boss",
                    profile_id=self.profile_id, screen_run_id=run_id,
                )
                outcomes.append(("won", run_id))
            except (FlowConflictError, ValueError) as exc:
                outcomes.append(("lost", run_id, type(exc).__name__))

        threads = [threading.Thread(target=claim, args=(run_id,)) for run_id in runs]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=3)

        self.assertEqual([item[0] for item in outcomes].count("won"), 1)
        self.assertEqual([item[0] for item in outcomes].count("lost"), 1)
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertIn(track["screen_run_id"], runs)
        with self.store._connection() as conn:
            bound = conn.execute(
                "SELECT id FROM screening_runs WHERE id IN (?, ?) "
                "AND EXISTS (SELECT 1 FROM flow_tracks WHERE screen_run_id = screening_runs.id)",
                tuple(runs),
            ).fetchall()
        self.assertEqual(len(bound), 1)

    def test_begin_ai_requires_exact_flow_id_and_keeps_track_unbound_on_invalid_source(self):
        flow = self._flow(key="round2-exact-flow")
        service = FlowService(self.store)
        missing = self._screen_run("round2-ai-missing")["id"]
        wrong = self._screen_run("round2-ai-wrong", "other-flow")["id"]
        missing_track = self._screen_run(
            "round2-ai-missing-track", flow["id"], include_track=False,
        )["id"]
        wrong_track = self._screen_run(
            "round2-ai-wrong-track", flow["id"], track_id="other-track",
        )["id"]
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO screening_runs "
                "(id, platform, status, source_count, match_count, mismatch_count, "
                "created_at, updated_at, started_at, profile_id, execution_params_json, record_kind) "
                "VALUES ('round2-ai-missing-profile', 'boss', 'queued', 0, 0, 0, "
                "'2026-01-01', '2026-01-01', '2026-01-01', NULL, ?, 'process_log')",
                (json.dumps({"platform": "boss", "flow_id": flow["id"]}),),
            )
        missing_profile = "round2-ai-missing-profile"
        for run_id in (missing, wrong, missing_track, wrong_track, missing_profile):
            with self.assertRaises(ValueError):
                service.begin_ai(
                    flow_id=flow["id"], platform="boss",
                    profile_id=self.profile_id, screen_run_id=run_id,
                )
            track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
            self.assertIsNone(track["screen_run_id"])

    def test_complete_track_binds_result_and_terminal_state_in_one_transaction(self):
        flow = self._flow(key="round2-complete-atomic")
        self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id,
            status="running", stage="ai",
        )
        wrong = self._screen_run("round2-result-wrong", "other-flow")["id"]
        service = FlowService(self.store)
        with self.assertRaises(ValueError):
            service.mark_result_ready(
                flow_id=flow["id"], platform="boss",
                profile_id=self.profile_id, result_run_id=wrong,
            )
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "running")
        self.assertIsNone(track["result_run_id"])

        # The next Flow is intentionally created only after the first Flow
        # reaches a terminal state; the active-track gate is part of the
        # production contract this test is exercising.
        self.store.update_flow_track(
            flow["id"], "boss", profile_id=self.profile_id,
            status="failed", stage="ai", error_code="result_source_invalid",
            reason="wrong source",
        )

        failed_flow = self._flow(key="round2-complete-failed")
        self.store.update_flow_track(
            failed_flow["id"], "boss", profile_id=self.profile_id,
            status="failed", stage="ai", error_code="ai_failed",
            reason="AI 筛选失败",
        )
        result = self._screen_run("round2-result-failed", failed_flow["id"])["id"]
        with self.assertRaises(FlowConflictError):
            service.mark_result_ready(
                flow_id=failed_flow["id"], platform="boss",
                profile_id=self.profile_id, result_run_id=result,
            )
        track = self.store.get_flow(failed_flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "failed")
        self.assertIsNone(track["result_run_id"])
        with self.assertRaises(FlowConflictError):
            self.store.update_flow_track(
                failed_flow["id"], "boss", profile_id=self.profile_id,
                status="done", stage="complete", result_run_id=result,
            )
        track = self.store.get_flow(failed_flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertIsNone(track["result_run_id"])

    def test_legacy_scrape_run_can_be_adopted_once_but_not_reused_by_another_flow(self):
        first = self._flow(key="round2-legacy-first")
        legacy = self._screen_run("round2-legacy-scrape")["id"]
        self.store.update_flow_track(
            first["id"], "boss", profile_id=self.profile_id,
            status="running", stage="scrape", screen_run_id=legacy,
        )
        ai = self._screen_run("round2-legacy-ai", first["id"])["id"]
        FlowService(self.store).begin_ai(
            flow_id=first["id"], platform="boss", profile_id=self.profile_id,
            screen_run_id=ai,
        )
        self.store.update_flow_track(
            first["id"], "boss", profile_id=self.profile_id,
            status="done", stage="complete",
        )
        second = self._flow(key="round2-legacy-second")
        with self.assertRaises(ValueError):
            self.store.bind_flow_track_runs(
                second["id"], "boss", profile_id=self.profile_id,
                scrape_run_id=legacy,
            )

    def test_preflight_failure_records_terminal_or_paused_track_state(self):
        service = FlowService(self.store)
        failed = self._flow(key="round2-preflight-failed")
        service.record_preflight_failure(
            flow_id=failed["id"], platform="boss", profile_id=self.profile_id,
            error_code="account_pool_empty", recoverable=False,
        )
        failed_track = self.store.get_flow(failed["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(failed_track["status"], "failed")
        self.assertEqual(failed_track["error_code"], "account_pool_empty")

        paused = self._flow(key="round2-preflight-paused")
        service.record_preflight_failure(
            flow_id=paused["id"], platform="boss", profile_id=self.profile_id,
            error_code="source_cdp_unavailable", recoverable=True,
        )
        paused_track = self.store.get_flow(paused["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(paused_track["status"], "paused")
        self.assertTrue(self.store.flow_has_active_tracks(self.profile_id))

    def test_flow_auto_ai_submit_failure_fails_track_after_claim(self):
        flow = self._flow(key="round2-ai-submit-failure")
        scrape_id = "round2-scrape-submit-failure"
        track_id = flow["tracks"][0]["id"]
        self.store.create_screening_run(
            scrape_id, profile_id=self.profile_id,
            execution_params={
                "platform": "boss", "flow_id": flow["id"], "track_id": track_id,
            },
        )
        self.store.create_scrape_search_run(
            scrape_id, self.profile_id, platform="boss", flow_id=flow["id"],
        )
        self.store.claim_flow_track_submission(
            flow["id"], "boss", profile_id=self.profile_id,
        )
        self.store.bind_flow_track_runs(
            flow["id"], "boss", profile_id=self.profile_id,
            scrape_run_id=scrape_id,
        )
        service = FlowService(self.store)
        service.mark_scrape_complete(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
        )
        tasks = {}
        ctx = SimpleNamespace(
            store=self.store,
            flow_service=service,
            tasks=tasks,
            lock=threading.RLock(),
            ai_platform_executor=_RejectingExecutor(),
            executor=_RejectingExecutor(),
            backend_version="test",
            account_for_run=lambda *_args: "account",
            ensure_scrape_source=lambda _task_id: {
                "kind": "scrape", "status": "done", "platform": "boss",
                "result": {"ok": True, "jobs": [{"platform_job_id": "job-1"}]},
            },
            register_pipeline_task=lambda task_id, kind, source_task_id=None: tasks.setdefault(
                task_id, {"kind": kind, "status": "queued", "source_task_id": source_task_id}
            ),
            run_ai_screen_task=lambda *_args, **_kwargs: None,
        )
        task_id = enqueue_auto_screen_for_scrape(None, ctx, scrape_id)
        # Submission rejection is reported by the worker path after the task
        # has been durably registered; the callable may return no task id on
        # the error response, but exactly one failed task must remain visible.
        self.assertEqual(len(tasks), 1)
        self.assertIn(task_id, (None, *tasks.keys()))
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "failed")
        self.assertEqual(track["stage"], "ai")

    def test_ai_claim_event_write_failure_closes_claimed_track(self):
        flow = self._flow(key="round2-ai-event-failure")
        run = self._screen_run("round2-ai-event", flow["id"])
        service = FlowService(self.store)
        original_append = self.store.append_task_event

        def reject_event(*_args, **_kwargs):
            raise RuntimeError("event write failed")

        self.store.append_task_event = reject_event
        try:
            with self.assertRaises(RuntimeError):
                service.begin_ai(
                    flow_id=flow["id"], platform="boss",
                    profile_id=self.profile_id, screen_run_id=run["id"],
                )
        finally:
            self.store.append_task_event = original_append
        track = self.store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(track["status"], "failed")
        self.assertEqual(track["error_code"], "flow_ai_start_failed")

    def test_scrape_completion_marker_failure_is_closed_on_the_track(self):
        calls = []

        class Marker:
            def mark_scrape_complete(self, **_kwargs):
                raise RuntimeError("marker exploded")

            def fail_track(self, **kwargs):
                calls.append(kwargs)

        class Store:
            def get_screening_run(self, _task_id):
                return {
                    "execution_params": {"flow_id": "flow-1", "platform": "boss"},
                    "platform": "boss", "profile_id": "profile-1",
                }

        ctx = SimpleNamespace(store=Store(), flow_service=Marker())
        _sync_flow_track_after_scrape(ctx, "scrape-1", "done")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["status"], "failed")
        self.assertEqual(calls[0]["error_code"], "scrape_failed")

    def test_recoverable_scrape_marker_persists_paused_track(self):
        calls = []

        class Marker:
            def fail_track(self, **kwargs):
                calls.append(kwargs)

            def operate_track(self, **_kwargs):
                self.fail("recoverable pause must use the durable failure path")

        class Store:
            def get_screening_run(self, _task_id):
                return {
                    "execution_params": {"flow_id": "flow-2", "platform": "zhilian"},
                    "platform": "zhilian", "profile_id": "profile-2",
                }

        ctx = SimpleNamespace(store=Store(), flow_service=Marker())
        _sync_flow_track_after_scrape(
            ctx, "scrape-2", "paused", error_code="source_cdp_unavailable",
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["status"], "paused")
        self.assertEqual(calls[0]["error_code"], "source_cdp_unavailable")


class B096Round4ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="b096-round4-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "round4-profile"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'round4', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )
        self.service = FlowService(self.store)

    def tearDown(self):
        if getattr(self, "capacity", None) is not None:
            self.capacity.shutdown(wait=True)
        self.temp.cleanup()

    def _flow(self, *, selection="all", key="round4-flow"):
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

    def _scrape_run(self, flow, platform, run_id, *, stage="scrape"):
        """Seed the durable scrape pair and advance one Track to its AI stage."""
        track = next(
            item for item in flow["tracks"] if item["platform"] == platform
        )
        self.store.create_screening_run(
            run_id,
            profile_id=self.profile_id,
            execution_params={
                "platform": platform,
                "flow_id": flow["id"],
                "track_id": track["id"],
                "auto_screen": True,
                "auto_screen_fields": {"salary": ["406"]},
                "auto_screen_profile": "画像",
            },
        )
        self.store.create_scrape_search_run(
            run_id, self.profile_id, platform=platform, flow_id=flow["id"],
            track_id=track["id"],
        )
        self.store.claim_flow_track_submission(
            flow["id"], platform, profile_id=self.profile_id,
        )
        self.store.bind_flow_track_runs(
            flow["id"], platform, profile_id=self.profile_id, scrape_run_id=run_id,
        )
        self.service.mark_scrape_complete(
            flow_id=flow["id"], platform=platform, profile_id=self.profile_id,
        )
        return track

    def _track(self, flow_id, platform):
        flow = self.store.get_flow(flow_id, profile_id=self.profile_id)
        return next(item for item in flow["tracks"] if item["platform"] == platform)

    def test_auto_screen_binds_ai_run_and_track_pause_succeeds(self):
        flow = self._flow(key="round4-auto-pause")
        self._scrape_run(flow, "boss", "round4-auto-boss-scrape")

        tasks = {}
        release = threading.Event()
        self.capacity = PlatformExecutionCapacity(thread_name_prefix="round4-auto")

        def register(task_id, kind, *, source_task_id=None):
            task = {
                "kind": kind, "status": "queued", "logs": [],
                "source_task_id": source_task_id,
                "stop_event": threading.Event(),
            }
            tasks[task_id] = task
            return task

        def run_ai(task_id, _fields, _summary, source_id, *_args, **_kwargs):
            tasks[task_id]["status"] = "running"
            self.assertTrue(release.wait(timeout=3))

        ctx = SimpleNamespace(
            store=self.store,
            flow_service=self.service,
            tasks=tasks,
            lock=threading.RLock(),
            ai_platform_executor=self.capacity,
            executor=self.capacity,
            backend_version="test",
            account_for_run=lambda *_args: "a",
            ensure_scrape_source=lambda _task_id: {
                "kind": "scrape", "status": "done", "platform": "boss",
                "result": {"ok": True, "jobs": [{"platform_job_id": "boss-1"}]},
            },
            register_pipeline_task=register,
            run_ai_screen_task=run_ai,
        )

        ai_task_id = enqueue_auto_screen_for_scrape(None, ctx, "round4-auto-boss-scrape")
        self.assertIsNotNone(ai_task_id)
        # 真实缺陷：轨道只有 scrape_run_id，AI run 从未绑定，
        # /tracks/boss/pause 只能对着已结束的抓取任务报 503。
        track = self._track(flow["id"], "boss")
        self.assertEqual(track["screen_run_id"], ai_task_id)

        app = Flask(__name__)
        register_flow_routes(app, ctx)
        response = app.test_client().post(
            f"/api/flows/{flow['id']}/tracks/boss/pause",
            json={"profile_id": self.profile_id},
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertTrue(tasks[ai_task_id]["stop_event"].is_set())
        self.assertEqual(
            tasks[ai_task_id]["stop_mode"], "pause",
        )
        self.assertEqual(self._track(flow["id"], "boss")["status"], "paused")
        release.set()

    def test_ensure_ai_run_bound_to_track_binds_takeover_run(self):
        """接管式续跑的新 run 落库后必须认领轨道（worker 侧同一树干入口）。"""
        from webui.flow_task_coordinator import ensure_ai_run_bound_to_track

        flow = self._flow(key="round4-takeover")
        self._scrape_run(flow, "zhilian", "round4-takeover-scrape")
        track = self._track(flow["id"], "zhilian")
        ai_run_id = "round4-takeover-screen"
        self.store.create_screening_run(
            ai_run_id,
            profile_id=self.profile_id,
            execution_params={
                "platform": "zhilian", "flow_id": flow["id"],
                "track_id": track["id"], "scrape_task_id": "round4-takeover-scrape",
            },
        )
        ctx = SimpleNamespace(store=self.store, flow_service=self.service)

        ensure_ai_run_bound_to_track(ctx, ai_run_id)

        current = self._track(flow["id"], "zhilian")
        self.assertEqual(current["screen_run_id"], ai_run_id)
        self.assertEqual(current["status"], "running")
        self.assertEqual(current["stage"], "ai")
        # 幂等：再走一次不改变事实。
        ensure_ai_run_bound_to_track(ctx, ai_run_id)
        self.assertEqual(self._track(flow["id"], "zhilian")["screen_run_id"], ai_run_id)

    def test_ensure_ai_run_bound_to_track_leaves_legacy_run_alone(self):
        from webui.flow_task_coordinator import ensure_ai_run_bound_to_track

        run_id = "round4-legacy-screen"
        self.store.create_screening_run(
            run_id, profile_id=self.profile_id,
            execution_params={"platform": "zhilian"},
        )
        ctx = SimpleNamespace(store=self.store, flow_service=self.service)
        self.assertIsNone(ensure_ai_run_bound_to_track(ctx, run_id))

    def test_ai_screen_route_binds_resumed_run_to_track(self):
        """续跑路径也必须把 AI run 绑回轨道：暂停才有可操作对象。

        真实一轮里两条轨道都从自动续跑进入 AI 阶段，绑定语句被
        ``if not resume_from_run_id`` 挡在外面，轨道只剩抓取 id。
        """
        from unittest import mock

        from tests.healthy_pipeline.harness import _authed_test_client, _make_app

        app, app_temp = _make_app()
        self.addCleanup(app_temp.cleanup)
        store = app.config["TASK_STORE"]
        ctx = app.config["PIPELINE_CONTEXT"]
        with store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'round4-app', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )
        flow = store.create_flow(
            profile_id=self.profile_id, selection="boss",
            start_key="round4-route-flow", confirmed_filters={"boss": {}},
        )
        track = flow["tracks"][0]
        scrape_id = "round4-route-scrape"
        ai_id = "round4-route-screen"
        store.create_screening_run(
            scrape_id, profile_id=self.profile_id,
            execution_params={
                "platform": "boss", "flow_id": flow["id"], "track_id": track["id"],
                "browser_account": "a", "cdp_port": 9222, "profile_key": "boss:a",
            },
        )
        store.create_scrape_search_run(
            scrape_id, self.profile_id, platform="boss",
            flow_id=flow["id"], track_id=track["id"],
        )
        store.claim_flow_track_submission(flow["id"], "boss", profile_id=self.profile_id)
        store.bind_flow_track_runs(
            flow["id"], "boss", profile_id=self.profile_id, scrape_run_id=scrape_id,
        )
        ctx.flow_service.mark_scrape_complete(
            flow_id=flow["id"], platform="boss", profile_id=self.profile_id,
        )
        store.create_screening_run(
            ai_id,
            profile_id=self.profile_id,
            frozen_filters={"salary": ["406"]},
            execution_params={
                "platform": "boss", "flow_id": flow["id"], "track_id": track["id"],
                "scrape_task_id": scrape_id,
                "screening_fields": {"salary": ["406"]},
                "profile_summary": "", "profile_facts": None,
                "browser_account": "a", "cdp_port": 9222, "profile_key": "boss:a",
            },
        )
        store.update_screening_run(ai_id, status="running", current_stage="ai_rough")
        store.update_screening_run(ai_id, status="paused", error_code="user_paused")

        submitted = []
        lane = SimpleNamespace(
            submit=lambda platform, fn, *args, **kwargs: submitted.append((platform, args)),
        )
        with (
            mock.patch.object(ctx, "ensure_scrape_source", lambda _tid: {
                "kind": "scrape", "status": "done", "platform": "boss",
                "result": {"ok": True, "jobs": [{"platform_job_id": "boss-1"}]},
            }),
            mock.patch.object(ctx, "activate_run_browser", lambda *_args: None),
            mock.patch.object(ctx, "platform_executor", lane),
            mock.patch.object(ctx, "ai_platform_executor", lane),
        ):
            response = _authed_test_client(app).post(
                "/api/ai-screen",
                json={
                    "scrape_task_id": scrape_id,
                    "platform": "boss",
                    "screening_fields": {"salary": ["406"]},
                    "profile_summary": "",
                },
            )
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(len(submitted), 1)

        current = store.get_flow(flow["id"], profile_id=self.profile_id)["tracks"][0]
        self.assertEqual(current["screen_run_id"], ai_id)
        self.assertEqual(current["status"], "running")
        self.assertEqual(current["stage"], "ai")

    def test_restart_binds_declared_ai_run_and_moves_track_off_running(self):
        """真实一轮的形状：轨道有抓取、AI run 自认属于该轨道却没绑定。

        重启后 AI run 已归一为 interrupted，轨道却仍是 running/ai，
        灵动岛说「已中断」、轨道卡却写「抓取中」并继续计时，
        暂停/恢复必然 503（没有可操作对象）。
        """
        flow = self._flow(key="round4-orphan")
        self._scrape_run(flow, "boss", "round4-orphan-scrape")
        track = self._track(flow["id"], "boss")
        ai_run_id = "round4-orphan-screen"
        self.store.create_screening_run(
            ai_run_id,
            profile_id=self.profile_id,
            execution_params={
                "platform": "boss", "flow_id": flow["id"],
                "track_id": track["id"], "scrape_task_id": "round4-orphan-scrape",
            },
        )
        self.store.update_screening_run(ai_run_id, status="running", current_stage="jd_detail")
        self.assertEqual(
            self.store.get_flow(flow["id"], profile_id=self.profile_id)
            ["tracks"][0]["stage"], "ai",
        )
        self.assertIsNone(self._track(flow["id"], "boss")["screen_run_id"])

        TaskStore(self.store.db_path)

        current = self._track(flow["id"], "boss")
        self.assertEqual(current["screen_run_id"], ai_run_id)
        self.assertEqual(current["status"], "interrupted")
        self.assertEqual(current["stage"], "ai")


class B096Round4TrackActionErrorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="b096-round4-action-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "round4-action-profile"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'round4', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )
        self.service = FlowService(self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_pause_without_any_bound_run_reports_unavailable_target(self):
        flow = self.store.create_flow(
            profile_id=self.profile_id, selection="zhilian",
            start_key="round4-no-run", confirmed_filters={"zhilian": {}},
        )
        track = flow["tracks"][0]
        self.store.claim_flow_track_submission(
            flow["id"], "zhilian", profile_id=self.profile_id,
        )
        self.store.update_flow_track(
            flow["id"], "zhilian", profile_id=self.profile_id,
            status="running", stage="ai",
        )
        app = Flask(__name__)
        register_flow_routes(app, SimpleNamespace(
            store=self.store, flow_service=self.service,
            tasks={}, lock=threading.RLock(),
        ))

        response = app.test_client().post(
            f"/api/flows/{flow['id']}/tracks/zhilian/pause",
            json={"profile_id": self.profile_id},
        )

        payload = response.get_json()
        self.assertEqual(response.status_code, 503, payload)
        # 真实缺陷：所有失败都归成笼统的「目标任务操作失败」，
        # 用户与前端都分不出是「这一线还没有可操作的筛选任务」。
        self.assertEqual(payload["error_code"], "flow_track_task_unavailable")
        self.assertNotEqual(payload["message"], "目标任务操作失败，请刷新任务状态后重试")
        self.assertEqual(
            self.store.get_flow(flow["id"], profile_id=self.profile_id)
            ["tracks"][0]["status"], "running",
        )
