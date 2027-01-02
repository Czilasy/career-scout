"""Spec 053 按契约归并的复审正本（原轮次复审文件合并，断言指纹守恒）。"""

from __future__ import annotations

import subprocess
import pathlib
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest import mock
from webui.execution_config import ExecutionConfigSnapshot, FrozenTaskScope
from webui.flow_service import FlowService
from webui.flow_task_state import FlowStateClosureError
from webui.runners.ai_screen_task import run_ai_screen_task
from webui.runners.pipeline_task import _sync_flow_track_after_scrape
from webui.store import TaskStore
from concurrent.futures import Future
from webui.flow_service import submit_platform_task
from flask import Flask
from webui.flow_service import FlowConflictError, FlowService
from webui.flow_future import attach_ai_future_failure, attach_scrape_future_failure
from webui.runners.pipeline_task import _durable_pause_guard
from webui.task_pause_support import pause_with_mode
from webui import platform_specs
from tests.coverage_manifests import baselines


class _Lane:
    def __init__(self):
        self.calls = []

    def submit(self, platform, fn, *args, **kwargs):
        self.calls.append((platform, fn, args, kwargs))
        future = Future()
        future.set_result(None)
        return future


class B096V2StructuralGuardTests(unittest.TestCase):
    DELIVERY_ALLOWED_PATHS = frozenset({
        ".specify/memory/constitution.md", "CHANGELOG.md", "README.md",
        "specs/009-ai-screen-trust/INDEX.md",
        "specs/009-ai-screen-trust/v2/contracts/domain-screening.md",
        "specs/009-ai-screen-trust/v2/plan.md",
        "specs/009-ai-screen-trust/v2/quickstart.md",
        "specs/009-ai-screen-trust/v2/tasks.md",
        "tests/ai/test_ai_domain_context.py", "tests/ai/test_ai_domain_recall.py",
        "tests/ai/test_ai_domain_repair.py", "tests/ai/test_ai_match.py",
        "tests/ai/test_ai_platform_filters.py",
        "tests/healthy_pipeline/test_pipeline_convergence_pending.py",
        "tests/test_ai_prompts.py", "tests/test_b096_production_flow.py",
        "tests/test_error_registry.py", "tests/test_screen_flow.py",
        "tests/test_b096_final_review.py",
        "webui/ai_domain_context.py", "webui/ai_domain_policy.py",
        "webui/ai_filters.py", "webui/ai_platform_adapter.py",
        "webui/ai_prompts.py", "webui/ai_screen_failure.py",
        "webui/ai_screening.py", "webui/error_registry.py",
        "webui/flow_task_state.py", "webui/prompt_texts.py",
        "webui/runners/ai_screen_jd.py", "webui/runners/ai_screen_task.py",
        "webui/screen_flow.py", "webui/src/errorCodes.ts",
        "webui/store_screen_resume_mixin.py",
        "webui/src/components/__tests__/ResultHistoryDrawer.spec.ts",
        "webui/src/views/__tests__/DiscoveryHistoryMode.spec.ts",
        "webui/src/views/__tests__/DiscoveryRecovery.spec.ts",
        "webui/src/views/__tests__/DiscoveryScrapeOnly.spec.ts",
        "webui/src/views/__tests__/DiscoveryView.spec.ts",
    })

    DELIVERY_BASE_COMMIT = "f43ed37"

    DELIVERY_END_COMMIT = "8e54488"

    ROOT = pathlib.Path(__file__).resolve().parents[1]

    def _assert_delivery_boundary(self, changed):
        self.assertEqual(sorted(set(changed) - self.DELIVERY_ALLOWED_PATHS), [])

    def _committed_chain_changes(self) -> set[str]:
        """保留原交付提交区间的范围审计。"""
        result = subprocess.run(
            ["git", "diff", "--name-only", f"{self.DELIVERY_BASE_COMMIT}..{self.DELIVERY_END_COMMIT}"],
            cwd=self.ROOT, check=True, capture_output=True, text=True,
            encoding="utf-8",
        )
        return {
            line.strip().replace("\\", "/")
            for line in result.stdout.splitlines()
            if line.strip()
        }

    def test_no_changes_outside_historical_delivery_boundary(self):
        self._assert_delivery_boundary(self._committed_chain_changes())

    def test_delivery_boundary_rejects_unapproved_files(self):
        for forbidden in ("webui/app.py", "webui/store.py",
                          "specs/046-parallel-platform-flow/v2/pre-v2-protected.sha256"):
            with self.subTest(path=forbidden), self.assertRaises(AssertionError):
                self._assert_delivery_boundary({forbidden})


class B096Round3ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="b096-round3-")
        self.store = TaskStore(pathlib.Path(self.temp.name) / "state" / "webui.db")
        self.profile_id = "round3-profile"
        with self.store._connection() as conn:
            conn.execute(
                "INSERT INTO candidate_profiles "
                "(id, name, confirmed_fields_json, ai_preference_json, created_at, updated_at) "
                "VALUES (?, 'round3', '{}', '{}', '2026-01-01', '2026-01-01')",
                (self.profile_id,),
            )

    def tearDown(self):
        self.temp.cleanup()

    def test_production_resume_dispatch_uses_the_flow_lane(self):
        lane = _Lane()
        legacy_executor = _Lane()
        ctx = SimpleNamespace(
            platform_executor=lane,
            executor=legacy_executor,
        )
        marker = []
        submit_platform_task(
            ctx, "flow-resume", "zhilian", lambda: marker.append("ran"),
        )
        self.assertEqual(lane.calls[0][0], "zhilian")
        self.assertEqual(legacy_executor.calls, [])

    def test_flow_dispatch_never_falls_back_to_global_executor(self):
        legacy_executor = _Lane()
        ctx = SimpleNamespace(executor=legacy_executor)
        with self.assertRaises(RuntimeError):
            submit_platform_task(ctx, "flow-without-lane", "boss", lambda: None)
        self.assertEqual(legacy_executor.calls, [])


REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _trunk_python_files() -> list[pathlib.Path]:
    excluded = set(baselines.TRUNK_RATCHET_EXCLUDED_FILES)
    out = []
    for p in sorted((REPO_ROOT / "webui").glob("*.py")):
        rel = p.relative_to(REPO_ROOT).as_posix()
        if rel not in excluded:
            out.append(p)
    return out


def count_tokens_in_texts(texts: dict[str, str], tokens: tuple[str, ...]) -> dict[str, int]:
    """纯函数：统计每份文本中冻结 token 的出现次数。"""
    return {k: sum(t.count(tok) for tok in tokens) for k, t in texts.items()}


def current_trunk_token_counts() -> dict[str, int]:
    texts = {
        p.relative_to(REPO_ROOT).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in _trunk_python_files()
    }
    counts = count_tokens_in_texts(texts, tuple(baselines.TRUNK_PLATFORM_TOKENS))
    return {k: v for k, v in counts.items() if v}


def trunk_ratchet_violations() -> list[str]:
    current = current_trunk_token_counts()
    base = baselines.TRUNK_PLATFORM_TOKEN_COUNTS
    violations = []
    for rel, cnt in sorted(current.items()):
        allowed = int(base.get(rel, 0))
        if cnt > allowed:
            violations.append(f"{rel}: {cnt} > 基线 {allowed}")
    # 新增注册平台键对树干的零容忍（基线名单外的注册表键在树干出现即违规）
    frozen = set(baselines.TRUNK_PLATFORM_TOKENS)
    new_keys = [s.key for s in platform_specs.PLATFORM_SPECS if s.key not in frozen]
    if new_keys:
        for p in _trunk_python_files():
            rel = p.relative_to(REPO_ROOT).as_posix()
            txt = p.read_text(encoding="utf-8", errors="replace")
            for k in new_keys:
                n = txt.count(k)
                if n:
                    violations.append(f"{rel}: 新增平台键 {k} 出现在树干 {n} 次")
    return violations


class TrunkPlatformRatchetTests(unittest.TestCase):
    """FR-024⑭ / T040：树干零平台名改为逐文件只降不升棘轮，注册点收敛。"""

    def test_current_trunk_ratchet_passes(self):
        self.assertEqual(trunk_ratchet_violations(), [])

    def test_added_platform_token_turns_red_in_pure_counter(self):
        base_text = {"webui/x.py": "plain trunk"}
        before = count_tokens_in_texts(base_text, baselines.TRUNK_PLATFORM_TOKENS)
        after = count_tokens_in_texts({"webui/x.py": "plain boss trunk"}, baselines.TRUNK_PLATFORM_TOKENS)
        self.assertEqual(before["webui/x.py"], 0)
        self.assertGreater(after["webui/x.py"], 0)

    def test_new_platform_registration_does_not_change_ratchet_baseline(self):
        before_counts = current_trunk_token_counts()
        before_tokens = tuple(baselines.TRUNK_PLATFORM_TOKENS)
        fake = platform_specs.PlatformSpec(
            key="fakeplat", display_name="假平台", short_label="假",
            default_cdp_port=19399, profile_suffix=".fakeplat",
            registration_module="webui.platforms_fakeplat",
        )
        with mock.patch.object(
            platform_specs, "PLATFORM_SPECS",
            tuple(platform_specs.PLATFORM_SPECS) + (fake,),
        ):
            after_counts = current_trunk_token_counts()
            after_tokens = tuple(baselines.TRUNK_PLATFORM_TOKENS)
            # 注册点加入新平台本身不引入任何树干违规
            self.assertEqual(trunk_ratchet_violations(), [])
        self.assertEqual(before_counts, after_counts)
        self.assertEqual(before_tokens, after_tokens)
        self.assertEqual(after_tokens, ("boss", "zhilian", "zhitong", "qiancheng", "liepin"))

    def test_trunk_ratchet_baseline_is_frozen_not_registry_derived(self):
        self.assertEqual(
            tuple(baselines.TRUNK_PLATFORM_TOKENS),
            ("boss", "zhilian", "zhitong", "qiancheng", "liepin"),
        )
