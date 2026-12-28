from __future__ import annotations

import pathlib
import tempfile
import unittest

from webui.flow_result_summary import (
    derive_round_result_status,
    pick_worst_integrity,
    summarize_flow_results,
)
from webui.store import TaskStore


def _snap(conclusion: str, label: str = "") -> dict:
    return {"conclusion": conclusion, "label": label or conclusion, "evidence_complete": conclusion == "succeeded"}


class FlowResultSummaryPureTests(unittest.TestCase):
    def test_result_status_truth_table_priority(self):
        cases = [
            (["done", "done"], "done"),
            (["scraped_only", "scraped_only"], "scraped_only"),
            (["partial", "done"], "partial"),
            (["partial", "missing"], "partial"),
            (["partial", "unknown"], "partial"),
            (["missing", "done"], "unknown"),
            (["unknown", "done"], "unknown"),
            (["done", "scraped_only"], "partial"),
            ([], "unknown"),
            (["done", "bogus"], "unknown"),
            ([None, "done"], "unknown"),
        ]
        for statuses, expected in cases:
            with self.subTest(statuses=statuses):
                self.assertEqual(derive_round_result_status(statuses), expected)

    def test_pick_worst_integrity_order_and_tie_and_invalid(self):
        order = ["succeeded", "empty", "partial", "interrupted", "unverifiable", "failed"]
        for index, weaker in enumerate(order):
            for stronger in order[index + 1:]:
                self.assertEqual(
                    (pick_worst_integrity([_snap(weaker), _snap(stronger)]) or {}).get("conclusion"),
                    stronger,
                )
        first = {**_snap("partial"), "marker": "first"}
        second = {**_snap("partial"), "marker": "second"}
        self.assertIs(pick_worst_integrity([first, second]), first)
        full = {**_snap("failed"), "label": "执行失败", "primary_code": "ai_error", "custom": [1]}
        self.assertIs(pick_worst_integrity([_snap("succeeded"), None, {}, {"conclusion": ""}, {"conclusion": "weird"}, "x", full]), full)
        self.assertEqual((pick_worst_integrity([_snap("succeeded"), full]) or {}).get("primary_code"), "ai_error")
        self.assertIsNone(pick_worst_integrity([None, {}, {"conclusion": "bogus"}, "bad"]))


class FlowResultSummaryStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = TaskStore(pathlib.Path(self.temp.name) / "webui.db")

    def tearDown(self):
        self.temp.cleanup()

    def _whitebox(self, kind: str, owner_id: str, conclusion: str) -> None:
        units = [{"unit_key": "u1", "stage": "s", "unit_kind": "unit"}]
        if conclusion == "partial":
            units.append({"unit_key": "u2", "stage": "s", "unit_kind": "unit"})
        run = self.store.create_whitebox_run(kind, owner_id, {"stages": ["s"], "units": units})
        if conclusion in ("succeeded", "partial"):
            self.store.upsert_whitebox_unit(run["id"], {
                "stage": "s", "unit_kind": "unit", "unit_key": "u1",
                "status": "succeeded", "evidence_complete": True, "unit_unique_count": 2,
            })
        if conclusion in ("partial", "failed"):
            self.store.upsert_whitebox_unit(run["id"], {
                "stage": "s", "unit_kind": "unit", "unit_key": "u2" if conclusion == "partial" else "u1",
                "status": "failed", "evidence_complete": True, "error_code": "unit_failed",
            })
        self.store.update_whitebox_summary(run["id"], {
            "conclusion": conclusion, "evidence_complete": conclusion == "succeeded",
        }, lifecycle_status="terminal")

    def test_summarize_collects_result_snapshot_and_task_state_integrity(self):
        self.store.create_screening_run("scrape-ok", execution_params={"platform": "boss"})
        self._whitebox("scrape", "scrape-ok", "succeeded")
        result_id = self.store.save_pipeline_result(
            {"jobs": [{"job_id": "j1", "platform_job_id": "j1", "title": "岗", "verdict": "match"}], "dropped": []},
            {"platform": "boss"}, status="done", execution_params={"scrape_task_id": "scrape-ok"},
        )
        self.store.create_screening_run("screen-failed", execution_params={"platform": "zhilian"})
        self._whitebox("screening", "screen-failed", "failed")

        summary = summarize_flow_results(self.store, {
            "tracks": [
                {"result_status": "done", "result_run_id": result_id, "scrape_run_id": "scrape-ok"},
                {"result_status": "missing", "result_run_id": None, "screen_run_id": "screen-failed"},
            ],
        })
        self.assertEqual(summary["result_status"], "unknown")
        self.assertIsInstance(summary["integrity"], dict)
        self.assertEqual((summary.get("integrity") or {}).get("conclusion"), "failed")
        self.assertTrue(summary["integrity"].get("label"))

    def test_summarize_scrape_only_run_integrity_and_missing_evidence_skip(self):
        self.store.create_screening_run("scrape-int", execution_params={"platform": "boss"})
        self._whitebox("scrape", "scrape-int", "interrupted")
        summary = summarize_flow_results(self.store, {
            "tracks": [
                {"result_status": "partial", "result_run_id": "missing-snapshot", "scrape_run_id": "x"},
                {"result_status": "partial", "result_run_id": None, "scrape_run_id": "scrape-int"},
                {"result_status": "partial"},
            ],
        })
        self.assertEqual(summary["result_status"], "partial")
        self.assertEqual((summary.get("integrity") or {}).get("conclusion"), "interrupted")

        empty = summarize_flow_results(self.store, {"tracks": [{"result_status": "done"}]})
        self.assertIsNone(empty["integrity"])


if __name__ == "__main__":
    unittest.main()
