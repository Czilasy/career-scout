# -*- coding: utf-8 -*-
"""054：猎聘 CDP Source 适配器与工厂测试。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts import login_state_cache
from webui.liepin.input_adapter import build_liepin_plan_item
from webui.liepin.source import LiepinCdpSource, make_liepin_cdp_source
from webui.source_breaker import SourceOutcome


def make_plan():
    return build_liepin_plan_item(
        keyword="Python", city="上海", location={}, combo_key="",
        target_pages=1, start_page=1, list_output_path=None, source_filters={},
    )


def job_dict():
    return {
        "platform": "liepin", "platform_job_id": "90000000",
        "canonical_url": "https://www.liepin.com/job/1990000000.shtml",
        "title": "示例岗位", "extra": {},
    }


class LiepinSourceTests(unittest.TestCase):
    def setUp(self):
        self._temp = tempfile.TemporaryDirectory(prefix="liepin-source-")
        self._state_path = Path(self._temp.name) / "login-state.json"
        login_state_cache.set_login_state_path(self._state_path)

    def tearDown(self):
        login_state_cache.reset_login_state_path()
        self._temp.cleanup()

    def test_constructor_contract(self):
        source = LiepinCdpSource(cdp_port=9226, browser_account="acct")
        self.assertEqual(source.platform, "liepin")
        self.assertEqual(source.profile_key, "liepin:acct")
        with self.assertRaises(ValueError):
            LiepinCdpSource(browser_account="acct", profile_key="boss:acct")
        with self.assertRaises(ValueError):
            LiepinCdpSource(cdp_port=0)

    def test_preflight_signal_mapping(self):
        source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok",
            list_runner=lambda _plan: {}, detail_runner=lambda *a, **kw: ("ok", {}),
        )
        self.assertTrue(source.preflight().ok)
        for signal, code in (
            ("not_logged_in", "source_login_required"),
            ("login_wall", "source_login_required"),
            ("verification", "source_verification_required"),
            ("risk_control", "source_verification_required"),
            ("rate_limited", "source_rate_limited"),
            ("blocked", "source_blocked"),
            ("about_blank", "source_invalid_output"),
            ("cdp_unreachable", "source_cdp_unavailable"),
            ("invalid_output", "source_invalid_output"),
        ):
            with self.subTest(signal=signal):
                s = LiepinCdpSource(
                    cdp_port=9226, browser_account="acct",
                    preflight_runner=lambda *_a, _sig=signal, **_kw: _sig,
                    list_runner=lambda _plan: {}, detail_runner=lambda *a, **kw: ("ok", {}),
                )
                outcome = s.preflight()
                self.assertFalse(outcome.ok)
                self.assertEqual(outcome.failed_code, code)

    def test_fetch_list_success_empty_and_failure(self):
        plan = make_plan()
        jobs = [{"platform": "liepin", "platform_job_id": "1", "title": "A"}]
        success = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok",
            list_runner=lambda _p: {
                "signal": "ok", "jobs": jobs, "quality_counts": {"page_raw": 1},
                "scope_complete": True, "stop_reason": "target_pages_reached", "total_count": 1,
            },
            detail_runner=lambda *a, **kw: ("ok", {}),
        )
        outcome = success.fetch_list(plan)
        self.assertTrue(outcome.ok)
        self.assertEqual(outcome.jobs, jobs)
        empty = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            list_runner=lambda _p: {
                "signal": "ok", "jobs": [], "quality_counts": {"page_raw": 0},
                "scope_complete": True, "stop_reason": "empty_page", "total_count": 0,
            },
            preflight_runner=lambda *_a, **_kw: "ok", detail_runner=lambda *a, **kw: ("ok", {}),
        )
        outcome = empty.fetch_list(plan)
        self.assertTrue(outcome.ok)
        self.assertTrue(outcome.empty_result)
        self.assertEqual(outcome.empty_evidence["marker"], "liepin_job_items_empty")
        failed = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            list_runner=lambda _p: {"signal": "verification", "jobs": []},
            preflight_runner=lambda *_a, **_kw: "ok", detail_runner=lambda *a, **kw: ("ok", {}),
        )
        outcome = failed.fetch_list(plan)
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.failed_code, "source_verification_required")

    def test_platform_cap_is_propagated_for_ui_attribution(self):
        plan = make_plan()
        source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok",
            list_runner=lambda _p: {
                "signal": "ok", "jobs": [{"platform": "liepin", "platform_job_id": "1", "title": "A"}],
                "quality_counts": {"page_raw": 42}, "page_evidence": [
                    {"page": 1, "stop_reason": "platform_limit", "platform_cap": True,
                     "source_exhausted": True, "scope_complete": True, "total_count": 42},
                ],
            },
            detail_runner=lambda *a, **kw: ("ok", {}),
        )
        outcome = source.fetch_list(plan)
        self.assertTrue(outcome.ok)
        self.assertEqual(outcome.stop_reason, "platform_limit")
        self.assertTrue(outcome.quality_counts["platform_cap"])
        self.assertTrue(outcome.source_exhausted)
        self.assertTrue(outcome.scope_complete)
        self.assertIn("platform_cap=1", outcome.safe_log)

    def test_resume_retry_injects_last_observed_total_page(self):
        plan = make_plan()
        seen_plans = []
        calls = {"n": 0}

        def list_runner(runner_plan):
            seen_plans.append(dict(runner_plan))
            calls["n"] += 1
            if calls["n"] == 1:
                return {
                    "signal": "ok", "jobs": [], "quality_counts": {"page_raw": 0},
                    "page_evidence": [
                        {"page": 1, "total_page": 21, "stop_reason": "platform_limit",
                         "platform_cap": True, "source_exhausted": True, "scope_complete": True},
                    ],
                }
            return {"signal": "ok", "jobs": []}

        source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok",
            list_runner=list_runner, detail_runner=lambda *a, **kw: ("ok", {}),
        )
        source.fetch_list(plan)
        self.assertNotIn("known_total_pages", seen_plans[0])
        retry_plan = {**plan, "start_page": 22}
        source.fetch_list(retry_plan)
        self.assertEqual(seen_plans[1]["known_total_pages"], 21)
        self.assertEqual(seen_plans[1]["start_page"], 22)

    def test_fetch_list_rejects_invalid_plan(self):
        source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok",
            list_runner=lambda _p: {}, detail_runner=lambda *a, **kw: ("ok", {}),
        )
        outcome = source.fetch_list({"platform": "liepin"})
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.failed_code, "source_invalid_output")

    def test_remote_params_filters_unsupported_salary(self):
        source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct", run_id="run-1",
            coarse_filter_provider=lambda _run_id: {
                "experience": ["3$5"], "degree": ["040"], "salary": ["5$10"],
                "finance_stage": ["02"], "publish_time": ["1"], "industry": ["H0009"],
            },
            preflight_runner=lambda *_a, **_kw: "ok",
            list_runner=lambda _p: {"signal": "ok", "jobs": []},
            detail_runner=lambda *a, **kw: ("ok", {}),
        )
        params = source._remote_params()
        self.assertEqual(params["workYearCode"], "3$5")
        self.assertEqual(params["eduLevel"], "040")
        self.assertEqual(params["compStage"], "02")
        self.assertEqual(params["pubTime"], "1")
        self.assertNotIn("salaryCode", params)

    def test_fetch_detail_success_missing_and_failure(self):
        payload = {
            "url": "https://www.liepin.com/job/1990000000.shtml",
            "jdText": "岗位职责：负责 Python 开发", "title": "示例岗位",
            "salary": "10-15k", "properties": "上海", "hasLoginWall": False,
            "hasVerification": False, "aboutBlank": False,
        }
        ok_source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok", list_runner=lambda _p: {},
            detail_runner=lambda _job, **_kw: ("ok", payload),
        )
        outcome = ok_source.fetch_detail(job_dict())
        self.assertTrue(outcome.ok)
        self.assertEqual(outcome.detail["platform"], "liepin")
        self.assertIn("Python", outcome.detail["jd"])
        verify_source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok", list_runner=lambda _p: {},
            detail_runner=lambda _job, **_kw: ("verification", {}),
        )
        outcome = verify_source.fetch_detail(job_dict())
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.failed_code, "source_verification_required")
        missing_source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok", list_runner=lambda _p: {},
            detail_runner=lambda _job, **_kw: ("ok", {**payload, "jdText": ""}),
        )
        outcome = missing_source.fetch_detail(job_dict())
        self.assertTrue(outcome.ok)
        self.assertEqual(outcome.detail["jd"], "")
        self.assertTrue(outcome.detail["extra"]["detail_missing"])

    def test_fetch_details_batch(self):
        payload = {
            "url": "https://www.liepin.com/job/1990000000.shtml",
            "jdText": "岗位职责：Python", "title": "示例岗位",
            "hasLoginWall": False, "hasVerification": False, "aboutBlank": False,
        }
        source = LiepinCdpSource(
            cdp_port=9226, browser_account="acct",
            preflight_runner=lambda *_a, **_kw: "ok", list_runner=lambda _p: {},
            detail_runner=lambda _job, **_kw: ("ok", payload),
        )
        progress = []
        results = source.fetch_details_batch(
            [job_dict(), {"platform": "liepin", "platform_job_id": "2", "canonical_url": "https://evil.com/x"}],
            on_item_done=progress.append,
        )
        self.assertEqual(progress, [1, 2])
        self.assertTrue(results["90000000"].ok)
        self.assertFalse(results["2"].ok)
        self.assertEqual(results["2"].failed_code, "source_invalid_output")

    def test_factory_injects_provider_and_discards_trunk_keys(self):
        source = make_liepin_cdp_source(
            store=None, run_id="run-x", browser_account="acct", cdp_port=9226,
            source_class=object, artifact_root="tmp", python_executable="py",
            in_process=True, default_port=9222,
            preflight_runner=lambda *_a, **_kw: "ok", list_runner=lambda _p: {},
            detail_runner=lambda *a, **kw: ("ok", {}),
        )
        self.assertIsInstance(source, LiepinCdpSource)
        self.assertEqual(source.cdp_port, 9226)
        self.assertIsNotNone(source._coarse_filter_provider)


if __name__ == "__main__":
    unittest.main()
