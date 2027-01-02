# -*- coding: utf-8 -*-
"""052 T020/T072-T074：树干扫描、树枝隔离与叶子隔离测试。"""

from __future__ import annotations

import ast
import json
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BRANCH_DIRS = (
    ROOT / "webui" / "qiancheng",
    ROOT / "scripts" / "qiancheng",
)

FORBIDDEN_IMPORT_PREFIXES = (
    "webui.boss",
    "webui.zhilian",
    "webui.zhitong",
    "scripts.boss",
    "scripts.zhilian",
    "scripts.zhitong",
)

TRUNK_FILES = (
    "webui/platforms_schema.py",
    "webui/execution_config.py",
    "webui/store_flow_core.py",
    "webui/cross_platform_dedupe.py",
    "webui/latest_round.py",
    "webui/app_support.py",
    "webui/search_packages.py",
    "webui/results_api.py",
    "webui/result_export.py",
    "webui/result_history_api.py",
    "webui/platforms_checks.py",
)

LEAF_TOKENS = ("51job", "jobDescribe", "isPromotion", "isExpire", "020000", "companyType")

FRONTEND_TRUNK_FILES = (
    "webui/src/parallelFilterMapping.ts",
    "webui/src/types.ts",
    "webui/src/composables/useDiscoveryState.ts",
    "webui/src/composables/useDiscoveryParallelFlow.ts",
    "webui/src/composables/useDiscoveryResults.ts",
    "webui/src/composables/useDiscoveryFlowCoordinator.ts",
    "webui/src/composables/useDiscoveryTasks.ts",
    "webui/src/composables/useDiscoverySearch.ts",
    "webui/src/composables/useScreenRoundFlow.ts",
    "webui/src/views/DiscoveryView.vue",
    "webui/src/components/ResultHistoryDrawer.vue",
    "webui/src/components/JobWorkspace.vue",
    "webui/src/components/OneClickScreenDialog.vue",
    "webui/src/components/BrowserAccountsDialog.vue",
)

BACKEND_TRUNK_FILES = (
    "webui/core_api.py",
    "webui/account_round_robin_sources.py",
    "webui/store_flow_core.py",
    "webui/platforms_filters.py",
    "webui/recruiter_activity.py",
    "webui/core.py",
    "webui/flow_preflight_recovery.py",
)

FRONTEND_EXTRA_TRUNK_FILES = (
    "webui/src/jobFeedback.ts",
    "webui/src/App.vue",
)

from tests.coverage_manifests.baselines import NEW_PLATFORM_TOKENS as _FROZEN_NEW_PLATFORM_TOKENS

NEW_PLATFORM_TOKENS = _FROZEN_NEW_PLATFORM_TOKENS  # 纳入 T040 冻结基线，不做注册表派生


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
        elif isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
    return names


class QianchengBoundaryTests(unittest.TestCase):
    def test_branch_does_not_import_other_platforms(self):
        for directory in BRANCH_DIRS:
            for path in directory.glob("*.py"):
                for name in _imports(path):
                    self.assertFalse(
                        name.startswith(FORBIDDEN_IMPORT_PREFIXES),
                        f"{path} imports {name}",
                    )

    def test_trunk_has_no_qiancheng_leaf_values(self):
        for relative in TRUNK_FILES:
            text = (ROOT / relative).read_text(encoding="utf-8")
            for token in LEAF_TOKENS:
                self.assertNotIn(token, text, f"{relative} contains {token}")

    def test_snapshots_keep_leaves_isolated(self):
        qiancheng = (ROOT / "data" / "qiancheng_filter_options.json").read_text(encoding="utf-8")
        for private_key in (
            "company_property", "welfare_tags", "job_category",
            "update_in", "urgent_only", "sort_by", "jobTerm",
        ):
            self.assertNotIn(private_key, qiancheng)
        for other in ("zhitong_filter_options.json", "zhitong_city_codes.json", "zhilian_city_codes.json"):
            text = (ROOT / "data" / other).read_text(encoding="utf-8")
            self.assertNotIn("qiancheng", text)

    def test_frontend_and_backend_trunk_have_no_new_platform_names(self):
        for relative in FRONTEND_TRUNK_FILES + FRONTEND_EXTRA_TRUNK_FILES + BACKEND_TRUNK_FILES:
            text = (ROOT / relative).read_text(encoding="utf-8")
            for token in NEW_PLATFORM_TOKENS:
                self.assertNotIn(token, text, f"{relative} contains {token}")

    def test_new_platform_tokens_frozen_not_registry_derived(self):
        from tests.coverage_manifests import baselines
        from webui import platform_specs

        with mock.patch.object(platform_specs, "PLATFORM_SPECS", ()):
            self.assertEqual(tuple(NEW_PLATFORM_TOKENS), ("zhitong", "qiancheng", "智通", "前程", "liepin", "猎聘"))
        self.assertEqual(tuple(baselines.NEW_PLATFORM_TOKENS), ("zhitong", "qiancheng", "智通", "前程", "liepin", "猎聘"))

    def test_qiancheng_city_codes_are_not_other_platform_codes(self):
        payload = json.loads(
            (ROOT / "data" / "qiancheng_city_codes.json").read_text(encoding="utf-8")
        )
        shanghai = next(city for city in payload["cities"] if city["name"] == "上海")
        self.assertEqual(shanghai["code"], "020000")
        self.assertNotEqual(shanghai["code"], "101020100")
        self.assertNotEqual(shanghai["code"], "530")


if __name__ == "__main__":
    unittest.main()
