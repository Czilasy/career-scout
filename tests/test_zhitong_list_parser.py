# -*- coding: utf-8 -*-
"""智通列表行解析、推广与词根过滤测试（051 T008）。"""

from __future__ import annotations

import copy
import unittest

from webui.zhitong import list_parser as lp


def _row(**overrides):
    row = {
        "posId": 9000001,
        "positionKey": "abcKEY123",
        "posName": "软件测试工程师",
        "salaryStr": "8-13K",
        "workLocationStr": "东莞-南城街道",
        "comName": "示例甲公司",
        "comShortName": "示例甲",
        "comIndustryStr": "电气机械/器材",
        "comPropertyStr": "民营",
        "employeeNumberStr": "100-499",
        "urlCityEn": "dongguan",
        "reqDegreeStr": "本科",
        "reqWorkYearStr": "经验3-5年",
        "cityName": "东莞",
        "townName": "南城街道",
        "posTypeFirstStr": "生产制造",
        "posTypeSecondStr": "普工",
        "posTypeThirdStr": "普工",
        "activeLabel": "3小时前活跃",
        "freDateStr": "刚刚",
        "complexLabelList": ["3-5年", "本科", "软件测试", "办公软件"],
        "taolabels": ["五险", "包吃"],
        "enhancedExposure": 0,
        "bProductionFlagEvery": 0,
    }
    row.update(overrides)
    return row


class ZhitongListRowTest(unittest.TestCase):
    def test_row_mapping(self) -> None:
        job = lp.parse_list_row(_row())
        self.assertEqual(job["platform"], "zhitong")
        self.assertEqual(job["platform_job_id"], "abcKEY123")
        self.assertEqual(job["job_id"], "abcKEY123")
        self.assertEqual(
            job["canonical_url"], "https://www.job5156.com/dongguan/job_abcKEY123",
        )
        self.assertEqual(job["title"], "软件测试工程师")
        self.assertEqual(job["company"], "示例甲公司")
        self.assertEqual(job["salary"], "8-13K")
        self.assertEqual(job["experience"], "经验3-5年")
        self.assertEqual(job["degree"], "本科")
        extra = job["extra"]
        self.assertEqual(extra["numeric_id"], "9000001")
        self.assertEqual(extra["company_industry"], "电气机械/器材")
        self.assertEqual(extra["company_property"], "民营")
        self.assertNotIn("company_nature", extra)
        self.assertEqual(extra["welfare_list"], ["五险", "包吃"])
        self.assertEqual(extra["keyword_tags"][0], "3-5年")
        self.assertEqual(extra["job_category_path"], "生产制造 / 普工 / 普工")
        self.assertEqual(extra["recruiter_activity_text"], "3小时前活跃")
        self.assertTrue(extra["recruiter_activity"]["known"])

    def test_missing_id_or_city_slug_skipped(self) -> None:
        self.assertIsNone(lp.parse_list_row(_row(positionKey="")))
        self.assertIsNone(lp.parse_list_row(_row(
            urlCityEn="", cityName="不存在城市",
        )))

    def test_missing_city_slug_skipped(self) -> None:
        self.assertIsNone(lp.parse_list_row(_row(
            urlCityEn="", cityName="不存在城市",
        )))


class ZhitongPromotionTest(unittest.TestCase):
    def test_default_rules_do_not_drop_natural_rows(self) -> None:
        self.assertFalse(lp.is_promotion_item(_row()))

    def test_verified_rule_drops_only_both_fields(self) -> None:
        self.assertTrue(lp.is_promotion_item(_row(
            enhancedExposure=7, bProductionFlagEvery=7,
        )))
        self.assertFalse(lp.is_promotion_item(_row(
            enhancedExposure=7, bProductionFlagEvery=0,
        )))
        self.assertFalse(lp.is_promotion_item(_row(
            enhancedExposure=0, bProductionFlagEvery=7,
        )))

    def test_injected_empty_rules_never_drop(self) -> None:
        self.assertFalse(lp.is_promotion_item(_row(
            enhancedExposure=7, bProductionFlagEvery=7,
        ), rules=()))

    def test_page_filter_counts_promotion(self) -> None:
        items = [
            _row(positionKey="k1"),
            _row(positionKey="k2", enhancedExposure=7, bProductionFlagEvery=7),
        ]
        jobs, counts = lp.filter_page_items(items, keyword="")
        self.assertEqual([job["platform_job_id"] for job in jobs], ["k1"])
        self.assertEqual(counts["promotion_filtered"], 1)


class ZhitongRootFilterTest(unittest.TestCase):
    def test_english_root_uses_word_boundary(self) -> None:
        roots = lp.extract_core_roots("IT")
        self.assertTrue(lp.row_matches_roots(_row(posName="IT工程师"), roots))
        self.assertTrue(lp.row_matches_roots(_row(posName="资深 IT 运维"), roots))
        self.assertFalse(lp.row_matches_roots(_row(posName="TITOK运营"), roots))
        self.assertFalse(lp.row_matches_roots(_row(posName="WAIT专员"), roots))

    def test_chinese_root_strips_generic_suffix(self) -> None:
        roots = lp.extract_core_roots("软件测试工程师")
        self.assertIn("软件测试", roots)
        self.assertTrue(lp.row_matches_roots(_row(posName="软件测试"), roots))
        self.assertTrue(lp.row_matches_roots(_row(
            posName="质量专员", complexLabelList=["软件测试"],
        ), roots))
        self.assertFalse(lp.row_matches_roots(_row(
            posName="销售经理", complexLabelList=["团队管理"],
            posTypeFirstStr="销售",
        ), roots))

    def test_empty_keyword_keeps_all_rows(self) -> None:
        self.assertEqual(lp.extract_core_roots("  "), [])
        self.assertTrue(lp.row_matches_roots(_row(posName="任意标题"), []))

    def test_page_filter_counts_irrelevant_and_duplicates(self) -> None:
        items = [
            _row(positionKey="k1", posName="软件测试工程师"),
            _row(positionKey="k2", posName="销售经理", complexLabelList=[],
                 posTypeFirstStr="销售", posTypeSecondStr="销售管理",
                 posTypeThirdStr="销售经理"),
            _row(positionKey="k1", posName="软件测试工程师"),
        ]
        jobs, counts = lp.filter_page_items(items, keyword="软件测试")
        self.assertEqual([job["platform_job_id"] for job in jobs], ["k1"])
        self.assertEqual(counts["irrelevant_filtered"], 1)
        self.assertEqual(counts["duplicate_filtered"], 1)

    def test_existing_jobs_deduped(self) -> None:
        items = [_row(positionKey="k1"), _row(positionKey="k2")]
        jobs, counts = lp.filter_page_items(
            items, keyword="", existing_jobs=[{"platform_job_id": "k1"}],
        )
        self.assertEqual([job["platform_job_id"] for job in jobs], ["k2"])
        self.assertEqual(counts["duplicate_filtered"], 1)


if __name__ == "__main__":
    unittest.main()
