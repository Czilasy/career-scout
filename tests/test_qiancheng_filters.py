# -*- coding: utf-8 -*-
"""052 T005：前程无忧字典快照与筛选映射测试。"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from webui.qiancheng import filters as qc


ROOT = Path(__file__).resolve().parent.parent


class QianchengSnapshotTests(unittest.TestCase):
    def setUp(self):
        qc.clear_snapshot_cache()

    def test_snapshot_counts_and_sources(self):
        options = qc.load_filter_options()
        self.assertEqual(options["verified_at"], "2026-12-31")
        counts = {
            "salary": 12,
            "experience": 6,
            "degree": 7,
            "scale": 7,
            "company_type": 11,
        }
        for key, expected in counts.items():
            rows = qc.dictionary_options(options, key)
            self.assertEqual(len(rows), expected, key)
            for row in rows:
                self.assertTrue(row["code"] and row["label"], key)
        self.assertEqual(len(qc.industry_roots()), 15)
        self.assertGreaterEqual(len(qc.industry_leaf_codes()), 100)

    def test_no_job_term_or_district_in_snapshot(self):
        raw = (ROOT / "data" / "qiancheng_filter_options.json").read_text(encoding="utf-8")
        self.assertNotIn("jobTerm", raw)
        self.assertNotIn("jobType", raw)
        city_raw = (ROOT / "data" / "qiancheng_city_codes.json").read_text(encoding="utf-8")
        payload = json.loads(city_raw)
        self.assertEqual(payload["verified_at"], "2026-12-31")
        self.assertGreaterEqual(len(payload["cities"]), 300)
        for city in payload["cities"]:
            self.assertEqual(len(str(city["code"])), 6)
            self.assertNotIn("districts", city)

    def test_city_lookup_does_not_cross_platform_or_district(self):
        self.assertEqual(qc.find_qiancheng_city("上海")["code"], "020000")
        self.assertEqual(qc.find_qiancheng_city("020000")["code"], "020000")
        self.assertIsNone(qc.find_qiancheng_city("黄浦区"))
        # BOSS 的上海码不得横移进前程无忧树叶。
        self.assertNotEqual(qc.find_qiancheng_city("上海")["code"], "101020100")

    def test_remote_params_map_official_codes_only(self):
        params = qc.to_remote_params({
            "salary": ["05"],
            "experience": ["03"],
            "degree": ["04"],
            "industry": ["113"],
            "scale": ["04"],
            "company_type": ["04"],
            "recruiter_activity": ["activity-week"],
        })
        self.assertEqual(params, {
            "salary": "05",
            "workYear": "03",
            "degree": "04",
            "industry": "113",
            "companySize": "04",
            "companyType": "04",
        })

    def test_remote_params_reject_non_leaf_industry_and_unknown_codes(self):
        params = qc.to_remote_params({
            "industry": ["100"],
            "salary": ["99"],
            "company_type": ["999"],
        })
        self.assertEqual(params, {})

    def test_company_type_is_the_only_private_filter(self):
        self.assertEqual(qc.QIANCHENG_PRIVATE_FILTER_KEYS, ("company_type",))
        self.assertNotIn("company_property", qc.QIANCHENG_FILTER_FIELDS)
        self.assertNotIn("welfare_tags", qc.QIANCHENG_FILTER_FIELDS)

    def test_missing_snapshot_disables_options(self):
        missing = Path(ROOT / "data" / "does_not_exist.json")
        self.assertEqual(qc.load_filter_options(missing), {})
        self.assertEqual(qc.load_city_codes(missing), {})


class QianchengFrontendMappingContractTests(unittest.TestCase):
    """前端统一档位映射必须与官方字典一致且单值，否则后端只取首档。"""

    TS_PATH = ROOT / "webui" / "src" / "qiancheng" / "filterMapping.ts"

    def _field_blocks(self) -> dict[str, str]:
        text = self.TS_PATH.read_text(encoding="utf-8")
        blocks: dict[str, str] = {}
        for field in ("salary", "experience", "degree", "industry", "scale"):
            match = re.search(rf"\n  {field}:\s*\{{(.*?)\n  \}}", text, re.S)
            self.assertIsNotNone(match, field)
            blocks[field] = match.group(1)
        return blocks

    def test_mapping_labels_exist_in_snapshot_and_are_single_valued(self):
        from webui.platforms import get_platform

        schema = get_platform("qiancheng").filter_schema
        for field, block in self._field_blocks().items():
            allowed = {option.label for option in schema.get_field(field).options}
            pairs = re.findall(r'"[^"]+"\s*:\s*\[([^\]]*)\]', block)
            self.assertTrue(pairs, field)
            for raw_labels in pairs:
                labels = re.findall(r'"([^"]*)"', raw_labels)
                self.assertLessEqual(
                    len(labels), 1, f"{field} 多档映射会被后端按首档截断",
                )
                for label in labels:
                    self.assertIn(
                        label, allowed, f"{field} 映射标签不在官方字典: {label}",
                    )


if __name__ == "__main__":
    unittest.main()
