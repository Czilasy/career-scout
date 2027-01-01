# -*- coding: utf-8 -*-
"""智通 ZhitongCdpSource 契约与信号测试（051 T019）。"""

from __future__ import annotations

import threading
import unittest
from unittest import mock

from webui.source_breaker import JobSource, SourceCircuitBreaker
from webui.zhitong import input_adapter as ia
from webui.zhitong.source import ZhitongCdpSource, make_zhitong_cdp_source


def _plan(**overrides):
    plan = ia.build_zhitong_plan_item(
        keyword="软件测试", city="东莞", location={}, combo_key="软件测试|东莞",
        target_pages=2, start_page=1, list_output_path=None,
        source_filters={}, existing_jobs=[],
    )
    plan.update(overrides)
    return plan


def _job(**overrides):
    job = {
        "platform": "zhitong",
        "platform_job_id": "k1",
        "canonical_url": "https://www.job5156.com/dongguan/job_k1",
    }
    job.update(overrides)
    return job


def _detail():
    return {
        "platform": "zhitong",
        "platform_job_id": "k1",
        "title": "软件测试",
        "company": "示例公司",
        "salary": "8-13K",
        "location": "东莞",
        "experience": "经验3-5年",
        "degree": "本科",
        "jd": "岗位职责",
        "canonical_url": "https://www.job5156.com/dongguan/job_k1",
        "source_url": "https://www.job5156.com/dongguan/job_k1",
        "recruiter_activity_text": "当前在线",
        "extra": {"welfare_list": ["五险"]},
    }


class ZhitongLoginStateCacheTest(unittest.TestCase):
    """预检结论要落进账号 × 平台登录态缓存，账号页才能看到智通状态。"""

    def setUp(self) -> None:
        import os
        import tempfile

        from scripts import login_state_cache as cache

        self.cache = cache
        self._tmp = tempfile.TemporaryDirectory()
        cache.set_login_state_path(os.path.join(self._tmp.name, "login-state.json"))

    def tearDown(self) -> None:
        self.cache.reset_login_state_path()
        self._tmp.cleanup()

    def _state(self, account: str = "acc") -> str:
        record = self.cache.read_login_state(account, "zhitong") or {}
        return str(record.get("state") or "")

    def test_logged_in_preflight_writes_state(self) -> None:
        source = ZhitongCdpSource(
            browser_account="acc", preflight_runner=lambda *_: "ok",
        )
        source.preflight()
        self.assertEqual(self._state(), "logged_in")

    def test_not_logged_in_preflight_writes_state(self) -> None:
        source = ZhitongCdpSource(
            browser_account="acc", preflight_runner=lambda *_: "not_logged_in",
        )
        source.preflight()
        self.assertEqual(self._state(), "not_logged_in")

    def test_restricted_signal_is_not_cached(self) -> None:
        source = ZhitongCdpSource(
            browser_account="acc", preflight_runner=lambda *_: "rate_limited",
        )
        source.preflight()
        self.assertEqual(self._state(), "")


class ZhitongSourceContractTest(unittest.TestCase):
    def test_is_job_source_and_defaults(self) -> None:
        source = ZhitongCdpSource(browser_account="acc")
        self.assertIsInstance(source, JobSource)
        self.assertEqual(source.platform, "zhitong")
        self.assertEqual(source.cdp_port, 9224)
        self.assertEqual(source.profile_key, "zhitong:acc")
        self.assertEqual(source.breaker.state()["open"], False)

    def test_invalid_port_and_profile_key_rejected(self) -> None:
        with self.assertRaises(ValueError):
            ZhitongCdpSource(cdp_port=0)
        with self.assertRaises(ValueError):
            ZhitongCdpSource(browser_account="acc", profile_key="boss:acc")


class ZhitongSourcePreflightTest(unittest.TestCase):
    def _source(self, signal, **kwargs):
        return ZhitongCdpSource(
            preflight_runner=lambda port, **_: signal, **kwargs,
        )

    def test_signal_mapping_and_breaker(self) -> None:
        cases = {
            "ok": None,
            "not_logged_in": "source_login_required",
            "login_wall": "source_login_required",
            "verification": "source_verification_required",
            "rate_limited": "source_rate_limited",
            "blocked": "source_blocked",
            "cdp_unreachable": "source_cdp_unavailable",
            "timeout": "source_timeout",
            "unexpected": "source_unknown_error",
        }
        for signal, expected in cases.items():
            source = self._source(signal)
            outcome = source.preflight()
            self.assertEqual(outcome.ok, expected is None, signal)
            if expected is not None:
                self.assertEqual(outcome.failed_code, expected, signal)

    def test_two_signals_open_breaker_then_block(self) -> None:
        source = self._source("not_logged_in")
        source.preflight()
        source.preflight()
        self.assertTrue(source.breaker.is_open())
        blocked = source.preflight()
        self.assertEqual(blocked.failed_code, "source_login_required")

    def test_success_records_success(self) -> None:
        source = self._source("ok")
        outcome = source.preflight()
        self.assertTrue(outcome.ok)
        self.assertEqual(source.breaker.state()["consecutive"], 0)

    def test_recheck_and_profile_switch(self) -> None:
        source = self._source("ok")
        self.assertTrue(source.recheck_login().ok)
        self.assertTrue(source.preflight_after_profile_switch().ok)


class ZhitongSourceListTest(unittest.TestCase):
    def test_invalid_plan_never_calls_runner(self) -> None:
        calls = []
        source = ZhitongCdpSource(list_runner=lambda plan: calls.append(plan) or {})
        plan = _plan()
        plan["stage"] = ["x"]
        outcome = source.fetch_list(plan)
        self.assertEqual(outcome.failed_code, "source_invalid_output")
        self.assertEqual(calls, [])

    def test_hash_drift_maps_to_input_drift(self) -> None:
        source = ZhitongCdpSource(list_runner=lambda plan: {})
        plan = _plan()
        plan["input_hash"] = "0" * 64
        outcome = source.fetch_list(plan)
        self.assertEqual(outcome.failed_code, "source_input_drift")

    def test_success_with_quality_counts(self) -> None:
        captured = {}

        def runner(plan):
            captured.update(plan)
            return {
                "signal": "ok",
                "jobs": [_job()],
                "quality_counts": {"promotion_filtered": 2, "page_raw": 5},
                "page_evidence": [{"page": 1, "scope_complete": True}],
            }

        source = ZhitongCdpSource(list_runner=runner)
        outcome = source.fetch_list(_plan())
        self.assertTrue(outcome.ok)
        self.assertEqual(len(outcome.jobs), 1)
        self.assertEqual(outcome.quality_counts["promotion_filtered"], 2)
        self.assertEqual(captured["cdp_port"], 9224)
        self.assertEqual(outcome.input_hash, _plan()["input_hash"])

    def test_default_runner_receives_callback_cancel_and_interval(self) -> None:
        """source 必须把回调/取消/页间隔当关键字参数交给真实 runner。"""
        seen = {}

        def fake_run(plan_item, *, on_page_completed=None, cancel_check=None,
                     sleeper=None, page_interval=1.2):
            seen.update(
                callback=on_page_completed, cancel_check=cancel_check,
                sleeper=sleeper, page_interval=page_interval,
            )
            return {"signal": "ok", "jobs": [], "page_evidence": []}

        with mock.patch("scripts.zhitong.search.run_search_plan", fake_run):
            source = ZhitongCdpSource()
            events = []
            outcome = source.fetch_list(_plan(), on_page_completed=events.append)

        self.assertTrue(outcome.ok)
        self.assertTrue(callable(seen["callback"]))
        self.assertTrue(callable(seen["cancel_check"]))
        self.assertTrue(callable(seen["sleeper"]))
        self.assertEqual(seen["page_interval"], source.min_page_interval)

    def test_empty_early_return_uses_top_level_scope(self) -> None:
        source = ZhitongCdpSource(list_runner=lambda plan: {
            "signal": "ok", "jobs": [], "page_evidence": [],
            "scope_complete": True, "stop_reason": "target_pages_reached",
        })
        outcome = source.fetch_list(_plan())
        self.assertTrue(outcome.ok)
        self.assertTrue(outcome.scope_complete)
        self.assertEqual(outcome.stop_reason, "target_pages_reached")

    def test_empty_result_reports_empty_with_evidence(self) -> None:
        source = ZhitongCdpSource(list_runner=lambda plan: {
            "signal": "ok", "jobs": [], "quality_counts": {},
            "page_evidence": [{"page": 1, "scope_complete": True}],
        })
        outcome = source.fetch_list(_plan())
        self.assertTrue(outcome.ok)
        self.assertTrue(outcome.empty_result)
        self.assertEqual(outcome.jobs, [])
        for key in ("kind", "fixture_version", "marker"):
            self.assertTrue(outcome.empty_evidence[key])

    def test_coarse_filter_provider_maps_and_drops_activity(self) -> None:
        captured = {}

        def runner(plan):
            captured.update(plan)
            return {"signal": "ok", "jobs": [_job()], "quality_counts": {}}

        source = ZhitongCdpSource(
            list_runner=runner,
            coarse_filter_provider=lambda run_id: {
                "degree": ["5"], "salary": ["s_5000_10000"],
                "recruiter_activity": ["week"], "stage": ["x"],
            },
        )
        source.fetch_list(_plan())
        self.assertEqual(captured["remote_params"]["degreeList"], "5")
        self.assertEqual(captured["remote_params"]["maxSalary"], "10000")
        self.assertNotIn("recruiter_activity", captured["remote_params"])
        self.assertNotIn("stage", captured["remote_params"])

    def test_runner_exception_is_unknown_error(self) -> None:
        def boom(plan):
            raise RuntimeError("boom")

        outcome = ZhitongCdpSource(list_runner=boom).fetch_list(_plan())
        self.assertEqual(outcome.failed_code, "source_unknown_error")

    def test_wall_signals_record_breaker(self) -> None:
        source = ZhitongCdpSource(list_runner=lambda plan: {"signal": "verification"})
        outcome = source.fetch_list(_plan())
        self.assertEqual(outcome.failed_code, "source_verification_required")
        self.assertEqual(source.breaker.state()["consecutive"], 1)


class ZhitongSourceDetailTest(unittest.TestCase):
    def test_detail_input_validation(self) -> None:
        source = ZhitongCdpSource(detail_runner=lambda job, **_: ("ok", _detail()))
        for bad, reason in (
            ({"platform": "boss", "platform_job_id": "k1", "canonical_url": "https://www.job5156.com/a/job_b"}, "platform_mismatch"),
            ({"platform": "zhitong", "platform_job_id": "", "canonical_url": "https://www.job5156.com/a/job_b"}, "missing_platform_job_id"),
            ({"platform": "zhitong", "platform_job_id": "k1", "canonical_url": "https://www.zhipin.com/job_detail/x.html"}, "platform_url_mismatch"),
        ):
            outcome = source.fetch_detail(bad)
            self.assertEqual(outcome.failed_code, "source_invalid_output", reason)
            self.assertIn(reason, outcome.failed_reason)

    def test_ok_merges_and_persists_extra(self) -> None:
        saved = {}

        def writer(platform, job_id, extra):
            saved.update({"platform": platform, "id": job_id, "extra": extra})

        job = {"platform": "zhitong", "platform_job_id": "k1",
               "canonical_url": "https://www.job5156.com/dongguan/job_k1",
               "title": "列表标题", "extra": {"welfare_list": ["五险", "包吃"]}}
        source = ZhitongCdpSource(
            detail_runner=lambda runner_job, **_: ("ok", _detail()),
            on_detail_extra=writer,
        )
        outcome = source.fetch_detail(job)
        self.assertTrue(outcome.ok)
        self.assertEqual(outcome.detail["jd"], "岗位职责")
        self.assertEqual(outcome.detail["title"], "列表标题")
        self.assertEqual(job["extra"]["welfare_list"], ["五险", "包吃"])
        self.assertEqual(saved["platform"], "zhitong")
        self.assertEqual(saved["id"], "k1")

    def test_detail_runner_receives_cdp_port(self) -> None:
        """单条详情必须把端口作为参数传给 runner；port=0 会让 CDP 直接不可达。"""
        seen = {}

        def runner(job, **kwargs):
            seen.update(kwargs)
            return "ok", _detail()

        ZhitongCdpSource(detail_runner=runner, cdp_port=9224).fetch_detail(_job())
        self.assertEqual(seen.get("cdp_port"), 9224)

    def test_detail_failure_mapping(self) -> None:
        for signal, expected in (
            ("not_found", "source_not_found"),
            ("invalid_output", "source_invalid_output"),
            ("verification", "source_verification_required"),
            ("timeout", "source_timeout"),
        ):
            source = ZhitongCdpSource(detail_runner=lambda job, **_: (signal, {}))
            outcome = source.fetch_detail(_job())
            self.assertEqual(outcome.failed_code, expected, signal)

    def test_unknown_runner_exception(self) -> None:
        def boom(job, **_):
            raise RuntimeError("x")

        outcome = ZhitongCdpSource(detail_runner=boom).fetch_detail(_job())
        self.assertEqual(outcome.failed_code, "source_unknown_error")


class ZhitongSourceBatchTest(unittest.TestCase):
    def test_batch_keys_and_callbacks(self) -> None:
        done: list[int] = []
        heartbeats: list[int] = []

        def batch_runner(jobs, **kwargs):
            callback = kwargs.get("event_callback")
            results = []
            for _job_item in jobs:
                if callback is not None:
                    callback()
                results.append(("ok", _detail()))
            return results

        source = ZhitongCdpSource(batch_detail_runner=batch_runner)
        results = source.fetch_details_batch(
            [_job(), _job(platform_job_id="k2")],
            on_item_done=done.append, event_callback=lambda: heartbeats.append(1),
            gap_min=1, gap_max=2, reset_every=3,
        )
        self.assertEqual(set(results), {"k1", "k2"})
        self.assertTrue(all(outcome.ok for outcome in results.values()))
        self.assertEqual(done, [1, 2])
        self.assertEqual(len(heartbeats), 2)

    def test_invalid_entries_get_idx_keys(self) -> None:
        source = ZhitongCdpSource(batch_detail_runner=lambda jobs, **_: [])
        results = source.fetch_details_batch([None, {"platform": "zhitong"}])
        self.assertIn("idx0", results)
        self.assertIn("idx1", results)
        self.assertFalse(results["idx0"].ok)

    def test_breaker_open_blocks_without_requests(self) -> None:
        called = []
        source = ZhitongCdpSource(
            batch_detail_runner=lambda jobs, **_: called.append(jobs) or [],
            breaker=SourceCircuitBreaker(),
        )
        source.breaker.record_signal("source_blocked")
        source.breaker.record_signal("source_blocked")
        results = source.fetch_details_batch([_job()])
        self.assertEqual(called, [])
        self.assertEqual(results["k1"].failed_code, "source_blocked")

    def test_wall_signal_skips_remaining_with_same_code(self) -> None:
        def batch_runner(jobs, **kwargs):
            return [("verification", {})] + [("skipped", {}) for _ in jobs[1:]]

        source = ZhitongCdpSource(batch_detail_runner=batch_runner)
        results = source.fetch_details_batch(
            [_job(), _job(platform_job_id="k2"), _job(platform_job_id="k3")],
        )
        self.assertEqual(results["k1"].failed_code, "source_verification_required")
        self.assertEqual(results["k2"].failed_code, "source_verification_required")
        self.assertEqual(results["k3"].failed_code, "source_verification_required")

    def test_cancel_marks_remaining_unclear(self) -> None:
        cancel = threading.Event()
        cancel.set()
        source = ZhitongCdpSource(
            batch_detail_runner=lambda jobs, **_: [], cancel_event=cancel,
        )
        results = source.fetch_details_batch([_job()])
        self.assertEqual(results["k1"].failed_code, "source_status_unclear")

    def test_retry_timeout_then_success(self) -> None:
        calls = {"n": 0}

        def detail_runner(job, **_):
            calls["n"] += 1
            return ("timeout", {}) if calls["n"] == 1 else ("ok", _detail())

        source = ZhitongCdpSource(
            detail_runner=detail_runner,
            batch_detail_runner=lambda jobs, **_: [("timeout", {}) for _ in jobs],
            sleeper=lambda *_: None,
        )
        results = source.fetch_details_batch([_job()])
        self.assertTrue(results["k1"].ok)
        self.assertEqual(calls["n"], 2)


class ZhitongSourceFactoryTest(unittest.TestCase):
    def test_factory_reads_auto_screen_fields(self) -> None:
        class _Store:
            def get_screening_run(self, run_id):
                return {"execution_params": {"auto_screen_fields": {
                    "platformValues": {"zhitong": {"degree": ["5"]}},
                }}}

        captured = {}

        def runner(plan):
            captured.update(plan)
            return {"signal": "ok", "jobs": [_job()], "quality_counts": {}}

        source = make_zhitong_cdp_source(_Store(), run_id="run-1", list_runner=runner)
        source.fetch_list(_plan())
        self.assertEqual(captured["remote_params"]["degreeList"], "5")

    def test_factory_ignores_store_errors(self) -> None:
        class _Store:
            def get_screening_run(self, run_id):
                raise RuntimeError("db down")

        source = make_zhitong_cdp_source(_Store(), run_id="run-1")
        self.assertEqual(source._remote_params(), {})


if __name__ == "__main__":
    unittest.main()
