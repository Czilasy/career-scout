# -*- coding: utf-8 -*-
"""智通树干挂载点与跨层联通测试（051 T020~T023、T029）。"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from webui import location_scope, recruiter_activity
from webui.app_support import PlatformExecutionCapacity
from webui.cross_platform_dedupe import DEDUPE_PEER_PLATFORMS
from webui.execution_config import _validate_platform
from webui.latest_round import _normalize_platform as normalize_latest_platform
from webui.search_packages import CONDITION_SNAPSHOT_VERSION, _normalize_condition_snapshot
from webui.store import TaskStore
from webui.workbench import normalize_job_link_for_platform


def _condition_snapshot(**overrides):
    snapshot = {
        "snapshotVersion": CONDITION_SNAPSHOT_VERSION,
        "mappingVersion": "mapping-v1",
        "unifiedValues": {
            key: [] for key in (
                "salary", "experience", "degree", "industry", "scale",
                "recruiter_activity",
            )
        },
        "platformValues": {"boss": {}, "zhilian": {}},
        "overrides": {"boss": {}, "zhilian": {}},
        "exclusiveValues": {"boss": {"stage": []}, "zhilian": {"company_nature": []}},
    }
    snapshot.update(overrides)
    return snapshot


class ZhitongTrunkRegistrationTest(unittest.TestCase):
    def test_platform_capacity_accepts_three_and_rejects_unknown(self) -> None:
        capacity = PlatformExecutionCapacity(platforms=("boss", "zhilian", "zhitong"))
        try:
            self.assertEqual(
                set(capacity._executors),
                {"boss", "zhilian", "zhitong"},
            )
        finally:
            capacity.shutdown()
        default_capacity = PlatformExecutionCapacity()
        try:
            self.assertIn("qiancheng", default_capacity._executors)
        finally:
            default_capacity.shutdown()
        with self.assertRaises(ValueError):
            PlatformExecutionCapacity(platforms=("boss", "mystery"))

    def test_execution_config_platform_validation(self) -> None:
        self.assertEqual(_validate_platform("zhitong"), "zhitong")
        self.assertEqual(_validate_platform("liepin"), "liepin")
        with self.assertRaises(ValueError):
            _validate_platform("mystery")

    def test_latest_round_keeps_zhitong(self) -> None:
        self.assertEqual(normalize_latest_platform("zhitong"), "zhitong")
        self.assertEqual(normalize_latest_platform("qiancheng"), "qiancheng")
        with self.assertRaises(ValueError):
            normalize_latest_platform("unknown")

    def test_dedupe_peer_table(self) -> None:
        self.assertEqual(DEDUPE_PEER_PLATFORMS["boss"], ("zhilian",))
        self.assertEqual(DEDUPE_PEER_PLATFORMS["zhilian"], ("boss",))
        self.assertEqual(DEDUPE_PEER_PLATFORMS["zhitong"], ("boss", "zhilian"))


class ZhitongLocationTest(unittest.TestCase):
    def test_district_lookup_by_snapshot(self) -> None:
        districts = location_scope.platform_districts("zhitong", "广州")
        self.assertTrue(districts)
        normalized = location_scope.normalize_locations("zhitong", [{
            "city_name": "广州", "district_name": "天河区",
            "city_code": "14030000", "district_code": "14030400",
        }])
        self.assertEqual(normalized[0]["district_name"], "天河区")
        self.assertEqual(normalized[0]["district_code"], "14030400")

    def test_business_circle_rejected(self) -> None:
        with self.assertRaises(ValueError):
            location_scope.normalize_locations("zhitong", [{
                "city_name": "广州", "district_name": "天河区",
                "city_code": "14030000", "district_code": "14030400",
                "business_name": "珠江新城", "business_code": "123",
            }])

    def test_cross_city_district_rejected(self) -> None:
        with self.assertRaises(ValueError):
            location_scope.normalize_locations("zhitong", [{
                "city_name": "深圳", "district_name": "天河区",
                "city_code": "14020000", "district_code": "14030400",
            }])

    def test_recruiter_activity_from_detail(self) -> None:
        detail = {
            "extra": {
                recruiter_activity.FIELD_KEY: {
                    "source": "zhitong", "text": "当前在线",
                    "last_online_ms": None, "age_lower_days": 0.0,
                    "age_upper_days": 0.0, "known": True,
                },
            },
        }
        fact = recruiter_activity.normalize_detail_activity("zhitong", detail)
        self.assertTrue(fact["known"])
        self.assertEqual(fact["source"], "zhitong")


class ZhitongLinkTest(unittest.TestCase):
    def test_official_link_accepted_others_rejected(self) -> None:
        self.assertEqual(
            normalize_job_link_for_platform(
                "https://www.job5156.com/dongguan/job_abc123", platform="zhitong",
            ),
            "https://www.job5156.com/dongguan/job_abc123",
        )
        self.assertEqual(
            normalize_job_link_for_platform(
                "https://www.zhipin.com/job_detail/x.html", platform="zhitong",
            ),
            "",
        )


class ZhitongTuningConditionsTest(unittest.TestCase):
    def test_legacy_payload_without_zhitong_still_normalizes(self) -> None:
        normalized = _normalize_condition_snapshot(_condition_snapshot())
        self.assertNotIn("zhitong", normalized["platformValues"])

    def test_zhitong_sections_recognized(self) -> None:
        named = {
            "boss": {}, "zhilian": {}, "zhitong": {"degree": ["5"]},
        }
        overrides = {"boss": {}, "zhilian": {}, "zhitong": {}}
        exclusive = {
            "boss": {"stage": []},
            "zhilian": {"company_nature": []},
            "zhitong": {
                "company_property": ["5"], "welfare_tags": [],
                "job_category": [], "update_in": ["7"],
                "urgent_only": [], "sort_by": ["0"],
            },
        }
        snapshot = _condition_snapshot(
            platformValues=named, overrides=overrides, exclusiveValues=exclusive,
        )
        normalized = _normalize_condition_snapshot(snapshot)
        self.assertEqual(normalized["platformValues"]["zhitong"]["degree"], ["5"])
        self.assertEqual(normalized["exclusiveValues"]["zhitong"]["update_in"], ["7"])


class ZhitongFlowStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="zhitong-flow-")
        self.store = TaskStore(Path(self.temp.name) / "webui.db")
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES ('p1', 'p1', '{}', '{}', '2026-01-01', '2026-01-01')"
            )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_zhitong_single_platform_flow(self) -> None:
        flow = self.store.create_flow(
            profile_id="p1", selection="zhitong", start_key="zt-single",
            confirmed_filters={"zhitong": {"degree": ["5"]}},
        )
        self.assertEqual([track["platform"] for track in flow["tracks"]], ["zhitong"])
        self.assertEqual(
            flow["tracks"][0]["confirmed_filters_snapshot"], {"degree": ["5"]},
        )

    def test_all_selection_creates_three_tracks_in_order(self) -> None:
        flow = self.store.create_flow(
            profile_id="p1", selection="all", start_key="zt-all",
            confirmed_filters={"boss": {}, "zhilian": {}, "zhitong": {}, "qiancheng": {}},
        )
        self.assertEqual(
            [track["platform"] for track in flow["tracks"]],
            ["boss", "zhilian", "zhitong", "qiancheng", "liepin"],
        )


if __name__ == "__main__":
    unittest.main()
