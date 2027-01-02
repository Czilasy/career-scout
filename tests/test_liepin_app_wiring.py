# -*- coding: utf-8 -*-
"""054：猎聘接线（平台容量、最新轮、AI 过滤器、条件快照）测试。"""

from __future__ import annotations

import unittest

from webui.ai_filters import _resolve_platform as resolve_ai_filter_platform
from webui.app_support import PlatformExecutionCapacity
from webui.latest_round import _normalize_platform
from webui.platform_specs import platform_keys
from webui.search_packages import SearchPackageError, _normalize_condition_snapshot


def _snapshot(with_liepin: bool) -> dict:
    platform = {"boss": {}, "zhilian": {}}
    overrides = {"boss": {}, "zhilian": {}}
    exclusive = {
        "boss": {"stage": []},
        "zhilian": {"company_nature": []},
    }
    if with_liepin:
        platform["liepin"] = {
            "salary": ["5$10"], "experience": ["3$5"], "degree": ["040"],
            "industry": ["H0009"], "scale": ["030"], "recruiter_activity": [],
            "finance_stage": ["02"], "publish_time": ["1"],
        }
        overrides["liepin"] = {}
        exclusive["liepin"] = {"finance_stage": ["02"], "publish_time": ["1"]}
    return {
        "snapshotVersion": 2,
        "mappingVersion": "b096-v2",
        "unifiedValues": {
            "salary": [], "experience": [], "degree": [], "industry": [],
            "scale": [], "recruiter_activity": [],
        },
        "platformValues": platform,
        "overrides": overrides,
        "exclusiveValues": exclusive,
    }


class LiepinAppWiringTests(unittest.TestCase):
    def test_execution_capacity_has_liepin_lane(self):
        capacity = PlatformExecutionCapacity()
        self.assertIn("liepin", capacity._PLATFORMS)
        self.assertEqual(capacity.submit("liepin", lambda: "ok").result(timeout=5), "ok")
        with self.assertRaises(ValueError):
            PlatformExecutionCapacity(("boss", "unknown"))
        self.assertEqual(
            platform_keys(),
            ("boss", "zhilian", "zhitong", "qiancheng", "liepin"),
        )

    def test_latest_round_accepts_liepin_and_rejects_unknown(self):
        self.assertEqual(_normalize_platform("liepin"), "liepin")
        self.assertEqual(_normalize_platform(None), "boss")
        with self.assertRaises(ValueError):
            _normalize_platform("unknown")

    def test_ai_filters_accept_liepin_and_reject_unknown(self):
        self.assertEqual(resolve_ai_filter_platform("liepin"), "liepin")
        self.assertEqual(resolve_ai_filter_platform(None), "boss")
        with self.assertRaises(ValueError):
            resolve_ai_filter_platform("unknown")

    def test_old_condition_snapshot_stays_unchanged(self):
        normalized = _normalize_condition_snapshot(_snapshot(False))
        self.assertEqual(set(normalized["platformValues"]), {"boss", "zhilian"})
        self.assertEqual(set(normalized["exclusiveValues"]), {"boss", "zhilian"})

    def test_liepin_condition_snapshot_round_trips(self):
        normalized = _normalize_condition_snapshot(_snapshot(True))
        self.assertEqual(normalized["platformValues"]["liepin"]["finance_stage"], ["02"])
        self.assertEqual(normalized["exclusiveValues"]["liepin"]["publish_time"], ["1"])

    def test_unknown_platform_in_snapshot_is_rejected(self):
        raw = _snapshot(True)
        raw["platformValues"]["unknown"] = {}
        with self.assertRaises(SearchPackageError):
            _normalize_condition_snapshot(raw)


if __name__ == "__main__":
    unittest.main()
