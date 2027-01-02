# -*- coding: utf-8 -*-
"""054：猎聘通过 HTTP 接口的接线与五轨并行基础测试。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from webui.app import create_app
from webui.store import TaskStore


class LiepinIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.db_path = root / "state" / "webui.db"
        self.app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "RESULT_DIR": str(root / "results"),
            "DB_PATH": str(self.db_path),
            "PYTHON_EXECUTABLE": __import__("sys").executable,
        })
        self.client = self.app.test_client()
        token = self.client.get("/api/session").get_json()["token"]
        self.client.environ_base["HTTP_X_BOSS_TOKEN"] = token

    def tearDown(self):
        self.temp.cleanup()

    def test_platforms_endpoint_lists_liepin(self):
        payload = self.client.get("/api/platforms").get_json()
        keys = [item["key"] for item in payload["platforms"]]
        self.assertEqual(keys, ["boss", "zhilian", "zhitong", "qiancheng", "liepin"])
        entry = next(item for item in payload["platforms"] if item["key"] == "liepin")
        self.assertEqual(entry["display_name"], "猎聘")
        self.assertTrue(entry["enabled_for_new_tasks"])

    def test_city_catalog_endpoint(self):
        response = self.client.get("/api/options?platform=liepin")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["platform"], "liepin")
        self.assertTrue(payload["cities"])
        self.assertTrue(any(city["label"] == "上海" for city in payload["cities"]))
        self.assertFalse(any(city["label"] == "全国" for city in payload["cities"]))

    def test_filter_labels_endpoint(self):
        response = self.client.get("/api/filter-labels?platform=liepin")
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload["platform"], "liepin")
        keys = [field["key"] for field in payload["fields"]]
        self.assertIn("finance_stage", keys)
        self.assertIn("publish_time", keys)
        self.assertNotIn("company_nature", keys)
        self.assertNotIn("jobKind", keys)
        finance = next(field for field in payload["fields"] if field["key"] == "finance_stage")
        self.assertEqual(len(finance["options"]), 9)

    def test_result_history_accepts_liepin(self):
        response = self.client.get("/api/result-history?platform=liepin")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["items"], [])

    def test_unknown_platform_is_rejected(self):
        response = self.client.get("/api/filter-labels?platform=unknown")
        self.assertGreaterEqual(response.status_code, 400)

    def test_nationwide_resolves_to_410_and_scope_preview_accepts_it(self):
        from webui.platforms import resolve_platform_city

        entry = resolve_platform_city("liepin", "全国")
        self.assertEqual(entry.name, "全国")
        self.assertEqual(entry.platform_code, "410")
        self.assertEqual(entry.mapping_version, 1)
        preview = self.client.post("/api/search-scope/preview", json={
            "platform": "liepin",
            "keywords": ["Python"],
            "scope_kind": "nationwide",
            "cities": [],
            "pages_per_combination": 1,
        })
        self.assertEqual(preview.status_code, 200, preview.get_data(as_text=True))
        scope = preview.get_json()["scope"]
        self.assertEqual(scope["platform"], "liepin")
        self.assertEqual(scope["scope_kind"], "nationwide")


class LiepinParallelFlowTests(unittest.TestCase):
    def test_all_selection_creates_five_tracks(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = TaskStore(Path(tmp) / "webui.db")
            with store._connection() as conn:
                conn.execute(
                    "INSERT INTO candidate_profiles "
                    "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                    "VALUES ('p1', 'p1', '{}', '{}', '2026-01-01', '2026-01-01')"
                )
            flow = store.create_flow(
                profile_id="p1", selection="all", start_key="liepin-parallel",
                confirmed_filters={
                    "boss": {}, "zhilian": {}, "zhitong": {},
                    "qiancheng": {}, "liepin": {"finance_stage": ["02"]},
                },
            )
            self.assertEqual(
                [track["platform"] for track in flow["tracks"]],
                ["boss", "zhilian", "zhitong", "qiancheng", "liepin"],
            )
            liepin_track = next(t for t in flow["tracks"] if t["platform"] == "liepin")
            self.assertEqual(liepin_track["confirmed_filters_snapshot"], {"finance_stage": ["02"]})

    def test_liepin_can_create_single_platform_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = TaskStore(Path(tmp) / "webui.db")
            with store._connection() as conn:
                conn.execute(
                    "INSERT INTO candidate_profiles "
                    "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                    "VALUES ('p1', 'p1', '{}', '{}', '2026-01-01', '2026-01-01')"
                )
            flow = store.create_flow(
                profile_id="p1", selection="liepin", start_key="liepin-single",
                confirmed_filters={"liepin": {"publish_time": ["1"]}},
            )
            self.assertEqual([t["platform"] for t in flow["tracks"]], ["liepin"])


if __name__ == "__main__":
    unittest.main()
