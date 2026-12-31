# -*- coding: utf-8 -*-
"""052 T026/T027：前程无忧 Source 契约与 factory 测试。"""

from __future__ import annotations

import unittest
from unittest import mock

from webui.qiancheng.source import QianchengCdpSource, make_qiancheng_cdp_source
from webui.source_factories import build_cdp_source


def _job(**overrides):
    job = {
        "platform": "qiancheng",
        "platform_job_id": "153287833",
        "canonical_url": "https://jobs.51job.com/shanghai/153287833.html",
        "title": "Python开发工程师",
        "jd": "岗位职责：写代码。",
        "jd_excerpt": "岗位职责：写代码。",
    }
    job.update(overrides)
    return job


def _plan():
    return {
        "platform": "qiancheng",
        "keyword": "Python",
        "city": {"name": "上海", "platform_code": "020000", "mapping_version": 1},
        "route_city_code": "020000",
        "area_id": "",
        "district_name": "",
        "combo_key": "Python|上海",
        "target_pages": 1,
        "start_page": 1,
        "page_size": 20,
        "list_output_path": None,
        "existing_jobs": [],
        "input_hash": "",
    }


class QianchengSourceTests(unittest.TestCase):
    def test_preflight_guest_is_ok(self):
        source = QianchengCdpSource(
            browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
            preflight_runner=lambda *_a, **_k: "ok",
        )
        self.assertTrue(source.preflight().ok)

    def test_preflight_verification_fails_closed(self):
        source = QianchengCdpSource(
            browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
            preflight_runner=lambda *_a, **_k: "verification",
        )
        outcome = source.preflight()
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.failed_code, "source_verification_required")

    def test_list_uses_top_level_scope_when_no_page_evidence(self):
        """目标页提前抓完时不产生页证据，结论仍要从 runner 顶层字段透传。"""
        from webui.qiancheng.input_adapter import compute_qiancheng_input_hash

        plan = _plan()
        plan["input_hash"] = compute_qiancheng_input_hash(plan, 1)
        source = QianchengCdpSource(
            browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
            preflight_runner=lambda *_a, **_k: "ok",
            list_runner=lambda _plan: {
                "signal": "ok", "jobs": [], "page_evidence": [],
                "quality_counts": {}, "stop_reason": "target_pages_reached",
                "source_exhausted": False, "scope_complete": True,
            },
        )
        outcome = source.fetch_list(plan)
        self.assertTrue(outcome.ok)
        self.assertTrue(outcome.scope_complete)
        self.assertEqual(outcome.stop_reason, "target_pages_reached")

    def test_list_success_and_input_drift(self):
        plan = _plan()
        from webui.qiancheng.input_adapter import compute_qiancheng_input_hash

        plan["input_hash"] = compute_qiancheng_input_hash(plan, 1)
        source = QianchengCdpSource(
            browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
            preflight_runner=lambda *_a, **_k: "ok",
            list_runner=lambda _plan: {
                "signal": "ok",
                "jobs": [_job()],
                "quality_counts": {"page_raw": 1},
                "page_evidence": [{"stop_reason": "target_pages_reached", "scope_complete": True}],
            },
        )
        outcome = source.fetch_list(plan)
        self.assertTrue(outcome.ok)
        self.assertEqual(len(outcome.jobs), 1)

        drifted = dict(plan)
        drifted["input_hash"] = "deadbeef"
        bad = source.fetch_list(drifted)
        self.assertFalse(bad.ok)
        self.assertEqual(bad.failed_code, "source_input_drift")

    def test_empty_result_carries_platform_evidence(self):
        plan = _plan()
        from webui.qiancheng.input_adapter import compute_qiancheng_input_hash

        plan["input_hash"] = compute_qiancheng_input_hash(plan, 1)
        source = QianchengCdpSource(
            browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
            preflight_runner=lambda *_a, **_k: "ok",
            list_runner=lambda _plan: {
                "signal": "ok",
                "jobs": [],
                "quality_counts": {"page_raw": 0},
                "page_evidence": [{
                    "stop_reason": "platform_limit", "platform_cap": True,
                    "total_count": 0, "scope_complete": True,
                }],
            },
        )
        outcome = source.fetch_list(plan)
        self.assertFalse(outcome.jobs)
        self.assertEqual(outcome.empty_evidence["marker"], "qiancheng_job_items_empty")

    def test_default_runner_receives_callback_cancel_and_interval(self):
        """source 必须把回调/取消/页间隔当关键字参数交给真实 runner。"""
        from webui.qiancheng.input_adapter import compute_qiancheng_input_hash

        plan = _plan()
        plan["input_hash"] = compute_qiancheng_input_hash(plan, 1)
        seen = {}

        def fake_run(plan_item, *, on_page_completed=None, cancel_check=None,
                     sleeper=None, page_interval=1.2):
            seen.update(
                callback=on_page_completed, cancel_check=cancel_check,
                sleeper=sleeper, page_interval=page_interval,
            )
            return {"signal": "ok", "jobs": [], "page_evidence": []}

        with mock.patch("scripts.qiancheng.search.run_search_plan", fake_run):
            source = QianchengCdpSource(
                browser_account="acct", cdp_port=9225,
                profile_key="qiancheng:acct",
                preflight_runner=lambda *_a, **_k: "ok",
            )
            events = []
            outcome = source.fetch_list(plan, on_page_completed=events.append)

        self.assertTrue(outcome.ok)
        self.assertTrue(callable(seen["callback"]))
        self.assertTrue(callable(seen["cancel_check"]))
        self.assertTrue(callable(seen["sleeper"]))
        self.assertEqual(seen["page_interval"], source.min_page_interval)

    def test_batch_detail_keeps_going_after_non_dict_item(self):
        source = QianchengCdpSource(
            browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
            preflight_runner=lambda *_a, **_k: "ok",
        )
        results = source.fetch_details_batch(["not-a-dict", _job()])
        self.assertEqual(results["idx0"].failed_code, "source_invalid_output")
        self.assertTrue(results["153287833"].ok)

    def test_detail_never_hits_network(self):
        source = QianchengCdpSource(
            browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
            preflight_runner=lambda *_a, **_k: "ok",
        )
        outcome = source.fetch_detail(_job())
        self.assertTrue(outcome.ok)
        self.assertEqual(outcome.detail["jd"], "岗位职责：写代码。")
        batch = source.fetch_details_batch([_job(), _job(platform_job_id="2")])
        self.assertEqual(set(batch), {"153287833", "2"})
        self.assertTrue(all(item.ok for item in batch.values()))

    def test_detail_rejects_foreign_url(self):
        source = QianchengCdpSource(
            browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
            preflight_runner=lambda *_a, **_k: "ok",
        )
        outcome = source.fetch_detail(_job(canonical_url="https://evil.example.com/a/1.html"))
        self.assertFalse(outcome.ok)
        self.assertEqual(outcome.failed_code, "source_invalid_output")

    def test_factory_registry_resolves_qiancheng(self):
        source = build_cdp_source(
            "qiancheng", store=None, browser_account="acct",
            cdp_port=9225, profile_key="qiancheng:acct", run_id="run-1",
        )
        self.assertIsInstance(source, QianchengCdpSource)
        self.assertEqual(source.platform, "qiancheng")
        made = make_qiancheng_cdp_source(
            None, browser_account="acct", cdp_port=9225,
            profile_key="qiancheng:acct",
        )
        self.assertIsInstance(made, QianchengCdpSource)


if __name__ == "__main__":
    unittest.main()
