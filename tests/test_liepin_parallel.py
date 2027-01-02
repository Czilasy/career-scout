# -*- coding: utf-8 -*-
"""054：猎聘分页并联/并行流程基础测试（五轨选择与单轨控制边界）。"""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from webui.app_support import PlatformExecutionCapacity
from webui.platform_specs import platform_keys
from webui.store import TaskStore


class LiepinParallelTests(unittest.TestCase):
    def test_five_platform_capacity_lanes(self):
        capacity = PlatformExecutionCapacity()
        try:
            self.assertEqual(set(capacity._PLATFORMS), set(platform_keys()))
            self.assertIn("liepin", capacity._PLATFORMS)
            future = capacity.submit("liepin", lambda: "liepin-ok")
            self.assertEqual(future.result(timeout=5), "liepin-ok")
        finally:
            capacity.shutdown()

    def test_platform_order_is_five_tracks(self):
        self.assertEqual(
            platform_keys(),
            ("boss", "zhilian", "zhitong", "qiancheng", "liepin"),
        )

    def test_liepin_lane_failure_does_not_block_other_lanes(self):
        capacity = PlatformExecutionCapacity()
        try:
            def fail():
                raise RuntimeError("liepin verification wall")

            failed = capacity.submit("liepin", fail)
            with self.assertRaises(RuntimeError):
                failed.result(timeout=5)
            for platform in ("boss", "zhilian", "zhitong", "qiancheng"):
                self.assertEqual(
                    capacity.submit(platform, lambda p=platform: f"{p}-ok").result(timeout=5),
                    f"{platform}-ok",
                )
        finally:
            capacity.shutdown()

    def test_liepin_track_failure_does_not_stop_sibling_tracks(self):
        with tempfile.TemporaryDirectory(prefix="liepin-parallel-") as temp:
            store = TaskStore(pathlib.Path(temp) / "webui.db")
            with store._connection() as conn:
                conn.execute(
                    "INSERT INTO candidate_profiles "
                    "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                    "VALUES ('p-par', 'p', '{}', '{}', '2026-01-01', '2026-01-01')"
                )
            flow = store.create_flow(
                profile_id="p-par", selection="all", start_key="parallel-liepin-fail",
                confirmed_filters={
                    "boss": {}, "zhilian": {}, "zhitong": {}, "qiancheng": {}, "liepin": {},
                },
            )
            for platform in ("boss", "zhilian", "zhitong", "qiancheng"):
                store.update_flow_track(
                    flow["id"], platform, profile_id="p-par",
                    status="running", stage="scrape",
                )
            store.update_flow_track(
                flow["id"], "liepin", profile_id="p-par",
                status="failed", stage="scrape",
                error_code="source_verification_required", reason="猎聘需要验证",
            )
            current = store.get_flow(flow["id"], profile_id="p-par")
            statuses = {track["platform"]: track["status"] for track in current["tracks"]}
            self.assertEqual(statuses["liepin"], "failed")
            for platform in ("boss", "zhilian", "zhitong", "qiancheng"):
                self.assertEqual(statuses[platform], "running")
            self.assertEqual(current["status"], "running")


if __name__ == "__main__":
    unittest.main()
