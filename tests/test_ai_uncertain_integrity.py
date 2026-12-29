"""纯 AI 拿不准 uncertain 不判失败 / 真实失败降级仍报 partial 与三类原因区分测试。"""

from __future__ import annotations

import threading
import unittest
from unittest import mock

from tests.healthy_pipeline.harness import _make_app, _authed_test_client, _wait_for_pipeline_task
from webui.runners import ai_screen_fine
from webui.whitebox import WhiteboxService


class UncertainFailureClassifierTests(unittest.TestCase):
    def test_classifies_normal_uncertain_as_non_failure(self):
        fn = getattr(ai_screen_fine, "is_failure_uncertain_job", None)
        self.assertIsNotNone(fn, "ai_screen_fine 缺少 is_failure_uncertain_job 分类函数")
        for reason in ("待确认", "仍需人工确认", "信息不足，仍需人工确认", "拿不准，需核实"):
            with self.subTest(reason=reason):
                self.assertFalse(fn({"verdict": "uncertain", "verdict_reason": reason, "jd": "JD"}))

    def test_classifies_jd_and_ai_failures_as_failure(self):
        fn = getattr(ai_screen_fine, "is_failure_uncertain_job", None)
        self.assertIsNotNone(fn, "ai_screen_fine 缺少 is_failure_uncertain_job 分类函数")
        cases = [
            {"verdict": "uncertain", "verdict_reason": "未抓到 JD，无法精筛"},
            {"verdict": "uncertain", "verdict_reason": "未抓到 JD（岗位详情请求超时），无法精筛",
             "jd_failed_code": "detail_timeout"},
            {"verdict": "uncertain", "verdict_reason": "AI 响应超时，请稍后重试，待人工确认"},
            {"verdict": "uncertain", "verdict_reason": "AI 返回了无法解析的内容，请重试，待人工确认"},
            {"verdict": "uncertain", "verdict_reason": "AI 服务限流，请求过于频繁，待人工确认"},
            {"verdict": "uncertain", "verdict_reason": "AI 未返回该岗位判定，待人工确认"},
            {"verdict": "uncertain", "verdict_reason": "AI 判定与已选条件矛盾，待人工确认"},
            {"verdict": "uncertain", "verdict_reason": "AI 精筛失败，待人工确认"},
        ]
        for job in cases:
            with self.subTest(reason=job["verdict_reason"]):
                self.assertTrue(fn(job))

    def test_non_uncertain_verdicts_are_not_uncertain_failures(self):
        fn = getattr(ai_screen_fine, "is_failure_uncertain_job", None)
        self.assertIsNotNone(fn, "ai_screen_fine 缺少 is_failure_uncertain_job 分类函数")
        self.assertFalse(fn({"verdict": "match", "verdict_reason": "AI 响应超时"}))
        self.assertFalse(fn({"verdict": "not_match", "verdict_reason": "技能不符"}))


class AiUncertainIntegrityIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.app, self.temp = _make_app()
        self.client = _authed_test_client(self.app)
        self.store = self.app.config["TASK_STORE"]
        self.headers = {"X-Boss-Token": self.app.config["API_TOKEN"]}

    def tearDown(self):
        executor = self.app.config.get("PIPELINE_EXECUTOR")
        if executor is not None:
            executor.shutdown(wait=True, cancel_futures=True)
        self.temp.cleanup()

    def _install_scrape_source(self, scrape_task_id, jobs):
        from webui.execution_config import ExecutionConfigSnapshot, normalize_scope
        from webui.store_helpers import _now

        state = self.store.get_advanced_config_state()
        config = ExecutionConfigSnapshot.create(state["last_custom_config"])
        scope = normalize_scope(
            keywords=["后端"], scope_kind="cities", cities=["上海"], pages_per_combination=1,
        )
        self.app.config["PIPELINE_TASKS"][scrape_task_id] = {
            "kind": "scrape", "status": "done", "progress": {}, "logs": [],
            "result": {
                "ok": True, "jobs": [dict(job) for job in jobs], "dropped": [],
                "total_scraped": len(jobs), "total_matched": len(jobs),
                "completed_combos": ["后端|上海"], "error": "",
            },
            "error": "", "stop_event": threading.Event(),
            "started_at": 1, "finished_at": 2,
            "config_digest": config.config_digest,
            "scope_digest": scope.scope_digest,
        }
        self.store.create_screening_run(
            scrape_task_id,
            frozen_filters={"keyword": "后端"},
            source_count=len(jobs),
            execution_params={
                "script_params": {"keyword": "后端", "city": ["上海"], "pages": 1},
                "execution_config": config.to_dict(),
                "frozen_scope": scope.to_dict(),
            },
            backend_version="test",
        )
        self.store.update_screening_run(scrape_task_id, status="running")
        self.store.update_screening_run(scrape_task_id, status="succeeded")
        whitebox = WhiteboxService(self.store)
        ref = whitebox.begin("scrape", scrape_task_id, {
            "stages": ["scrape_list"],
            "units": [{
                "unit_key": "后端|上海", "unit_kind": "keyword_city",
                "stage": "scrape_list", "planned_pages": 1, "required": True,
            }],
        })
        for event_type, payload in (
            ("page_completed", {
                "page": 1, "planned_pages": 1, "returned_count": len(jobs),
                "new_unique_count": len(jobs), "has_more": False, "resume_page": 2,
                "scope_complete": True, "source_exhausted": True,
                "stop_reason": "target_reached" if jobs else "explicit_empty",
            }),
            ("scope_completed", {
                "scope_complete": True, "source_exhausted": True,
                "returned_total_count": len(jobs), "unit_unique_count": len(jobs),
                "stop_reason": "target_reached" if jobs else "explicit_empty",
            }),
        ):
            whitebox.record(ref, {
                "idempotency_key": f"{event_type}:{scrape_task_id}",
                "event_type": event_type, "occurred_at": _now(),
                "stage": "scrape_list", "unit_kind": "keyword_city",
                "unit_key": "后端|上海", "attempt_no": 1,
                "required_evidence": True, "payload": payload,
            })
        whitebox.finalize(ref, lifecycle_end="succeeded")
        self.store.save_ai_settings("http://example.invalid", "test-ref", status="ready")

    def _run_screen(self, scrape_task_id, jobs, *, detail_result, match_result):
        self._install_scrape_source(scrape_task_id, jobs)
        with mock.patch("webui.ai.retrieve_api_key", return_value="key"), \
                mock.patch("webui.ai.screen_jobs", return_value={
                    "kept": [job["job_id"] for job in jobs], "dropped": [],
                }), \
                mock.patch("webui.pipeline_exec.ensure_chrome_ready", return_value=(True, "")), \
                mock.patch.object(self.app.config["PIPELINE_CONTEXT"], "source_class", return_value=object()), \
                mock.patch("webui.pipeline_exec.fetch_job_details", return_value=detail_result), \
                mock.patch("webui.pipeline_exec.close_debug_chrome"), \
                mock.patch("webui.ai.match_jds", return_value=match_result):
            response = self.client.post(
                "/api/ai-screen",
                json={
                    "screening_fields": {"keyword": "后端"},
                    "profile_summary": "后端工程师",
                    "scrape_task_id": scrape_task_id,
                },
                headers=self.headers,
            )
            self.assertEqual(response.status_code, 200, response.get_json())
            task_id = response.get_json()["task_id"]
            finished = _wait_for_pipeline_task(self.client, task_id)
        events = self.store.list_task_events(task_id)
        job_fail_ids = [
            str(e.get("payload", {}).get("job_id") or "")
            for e in events if e.get("type") == "job_fail"
        ]
        snapshot = self.store.load_latest_pipeline_result()
        self.assertIsNotNone(snapshot)
        snapshot_run_id = snapshot["run_id"]
        stored_integrity = WhiteboxService(self.store).integrity_for_result(snapshot_run_id)
        return finished, job_fail_ids, snapshot_run_id, stored_integrity

    def test_pure_normal_uncertain_is_succeeded_without_job_fail(self):
        jobs = [
            {"job_id": "u-ok-1", "title": "后端工程师A"},
            {"job_id": "u-ok-2", "title": "后端工程师B"},
            {"job_id": "m-ok-3", "title": "后端工程师C"},
        ]
        detail_result = {
            "jobs": [{**j, "jd": "负责后端服务开发与维护"} for j in jobs],
            "hard_stop": False, "hard_stop_code": None, "stopped": False, "fetched": 3,
        }
        match_result = {
            "verdicts": {
                "u-ok-1": {"verdict": "uncertain", "reason": "信息不足，仍需人工确认"},
                "u-ok-2": {"verdict": "uncertain", "reason": "拿不准，需核实"},
                "m-ok-3": {"verdict": "match", "reason": "技能匹配"},
            },
            "degraded": False,
        }
        finished, job_fail_ids, snapshot_run_id, stored_integrity = self._run_screen(
            "pure-unsure-source", jobs, detail_result=detail_result, match_result=match_result,
        )
        self.assertEqual(job_fail_ids, [])
        self.assertEqual(finished["integrity"]["conclusion"], "succeeded", finished.get("integrity"))
        self.assertEqual(stored_integrity["conclusion"], "succeeded", stored_integrity)
        self.assertEqual(
            self.store.get_screening_run(snapshot_run_id)["pending_count"], 2,
            "正常拿不准岗位仍应保留在待确认桶计数中",
        )

    def test_ai_timeout_uncertain_still_partial_and_job_fail(self):
        jobs = [{"job_id": "u-fail-1", "title": "后端工程师"}]
        detail_result = {
            "jobs": [{**jobs[0], "jd": "负责后端服务开发"}],
            "hard_stop": False, "hard_stop_code": None, "stopped": False, "fetched": 1,
        }
        match_result = {
            "verdicts": {
                "u-fail-1": {
                    "verdict": "uncertain",
                    "reason": "AI 响应超时，请稍后重试，待人工确认",
                },
            },
            "degraded": True,
            "fallback_reasons": ["timeout"],
        }
        finished, job_fail_ids, _snapshot_run_id, stored_integrity = self._run_screen(
            "ai-timeout-source", jobs, detail_result=detail_result, match_result=match_result,
        )
        self.assertEqual(job_fail_ids, ["u-fail-1"])
        self.assertIn(stored_integrity["conclusion"], ("partial", "unverifiable"), stored_integrity)
        self.assertNotEqual(stored_integrity["conclusion"], "succeeded")
        self.assertEqual(finished["integrity"]["conclusion"], stored_integrity["conclusion"])

    def test_ai_missing_job_uncertain_without_degraded_still_partial(self):
        jobs = [
            {"job_id": "u-miss-1", "title": "后端工程师A"},
            {"job_id": "m-ok-2", "title": "后端工程师B"},
        ]
        detail_result = {
            "jobs": [{**j, "jd": "负责后端服务开发"} for j in jobs],
            "hard_stop": False, "hard_stop_code": None, "stopped": False, "fetched": 2,
        }
        match_result = {
            "verdicts": {
                "u-miss-1": {"verdict": "uncertain", "reason": "AI 未返回该岗位判定，待人工确认"},
                "m-ok-2": {"verdict": "match", "reason": "技能匹配"},
            },
            "degraded": False,
        }
        _finished, job_fail_ids, _snapshot_run_id, stored_integrity = self._run_screen(
            "ai-missing-source", jobs, detail_result=detail_result, match_result=match_result,
        )
        self.assertEqual(job_fail_ids, ["u-miss-1"])
        self.assertEqual(stored_integrity["conclusion"], "partial", stored_integrity)


if __name__ == "__main__":
    unittest.main()
