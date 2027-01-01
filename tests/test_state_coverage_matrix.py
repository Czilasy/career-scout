"""Spec 053 T052/T054：状态轴与结果分桶双向覆盖守卫（FR-026）。

清单与产品常量集合双向比对；每个清单项必须有真实存在、含该值字面量与断言的测试方法。
纯 AST 静态核验，不修改任何产品或测试文件。
"""

from __future__ import annotations

import ast
import pathlib
import unittest
from dataclasses import dataclass

from tests.coverage_manifests.states import STATE_COVERAGE
from webui.store_constants import RUN_STATUSES, TASK_STATUSES, TASK_TO_RUN_STATUS
from webui.store_runs import SCREENING_VERDICT_VALUES

ROOT = pathlib.Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class MatrixCell:
    axis: str
    subject: str
    dimension: str
    grade: str
    result: str
    detail: str


def code_state_entries() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for v in sorted(TASK_STATUSES):
        out[f"task:{v}"] = {"domain": "task", "value": v, "maps_to": TASK_TO_RUN_STATUS.get(v)}
    for v in sorted(RUN_STATUSES):
        out[f"run:{v}"] = {"domain": "run", "value": v}
    for v in sorted(SCREENING_VERDICT_VALUES):
        out[f"verdict:{v}"] = {"domain": "verdict", "value": v}
    return out


def manifest_code_gaps(manifest: dict, code_entries: dict) -> list[tuple[str, str]]:
    gaps: list[tuple[str, str]] = []
    for k in sorted(set(manifest) - set(code_entries)):
        gaps.append((k, "状态/分桶清单已登记但产品常量集合中不存在该值"))
    for k in sorted(set(code_entries) - set(manifest)):
        gaps.append((k, "产品状态/结果分桶常量新增了该值，但状态清单未登记"))
    for k in sorted(set(manifest) & set(code_entries)):
        m, c = manifest[k], code_entries[k]
        if m.get("domain") != c["domain"] or m.get("value") != c["value"]:
            gaps.append((k, f"清单 domain/value 与代码发现不一致: {m.get('value')!r} vs {c['value']!r}"))
        if c["domain"] == "task" and m.get("maps_to") != c["maps_to"]:
            gaps.append((k, f"统一状态映射 maps_to={m.get('maps_to')!r} 与 TASK_TO_RUN_STATUS={c['maps_to']!r} 不一致"))
    return gaps


def _is_assert_call(node: ast.Call) -> bool:
    fn = node.func
    if isinstance(fn, ast.Attribute):
        return fn.attr.startswith("assert") or fn.attr in ("fail", "raises")
    if isinstance(fn, ast.Name):
        return fn.id.startswith("assert")
    return False


def _literal_val(node: ast.AST) -> tuple[bool, object]:
    try:
        return True, ast.literal_eval(node)
    except Exception:
        return False, None


def _same_const_value(a: ast.AST, b: ast.AST) -> bool:
    (oka, va), (okb, vb) = _literal_val(a), _literal_val(b)
    return ast.dump(a) == ast.dump(b) or (oka and okb and va == vb)


def _non_hollow_assert(node: ast.AST) -> bool:
    if isinstance(node, ast.Assert):
        t = node.test
        if isinstance(t, ast.Constant): return False
        if isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], (ast.Eq, ast.Is)):
            return not _same_const_value(t.left, t.comparators[0])
        return True
    if isinstance(node, ast.Call) and _is_assert_call(node):
        fn = node.func
        fname = fn.attr if isinstance(fn, ast.Attribute) else fn.id
        if fname in ("assertEqual", "assertIs") and len(node.args) >= 2: return not _same_const_value(node.args[0], node.args[1])
        return not (fname in ("assertTrue", "assertFalse") and node.args and isinstance(node.args[0], ast.Constant))
    return False


def _method_covers_value(fn: ast.FunctionDef, value: str) -> bool:
    has_val = False
    for node in ast.walk(fn):
        if isinstance(node, ast.Assert):
            has_val = has_val or any(isinstance(m, ast.Constant) and m.value == value for m in ast.walk(node.test))
        elif isinstance(node, ast.Call) and _is_assert_call(node):
            has_val = has_val or any(isinstance(m, ast.Constant) and m.value == value for a in node.args[:2] for m in ast.walk(a))
        elif isinstance(node, (ast.Call, ast.Dict, ast.Tuple, ast.List)):
            has_val = has_val or any(isinstance(m, ast.Constant) and m.value == value for m in ast.walk(node))
    for n in ast.walk(fn):
        if (isinstance(n, ast.Assert) or (isinstance(n, ast.Call) and _is_assert_call(n))) and _non_hollow_assert(n):
            parts = [n.test] if isinstance(n, ast.Assert) else list(n.args[:2])
            if has_val and any(not _literal_val(p)[0] for p in parts):
                return True
    return False


def state_entry_issues(entry: dict, file_text: str | None) -> list[str]:
    if file_text is None:
        return [f"测试文件不存在: {entry.get('test_file')}"]
    tree = ast.parse(file_text)
    by_name: dict[str, list[ast.FunctionDef]] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.FunctionDef):
            by_name.setdefault(n.name, []).append(n)
    issues: list[str] = []
    names = tuple(entry.get("test_names") or ())
    if not names:
        issues.append("清单未登记任何守护该状态的测试方法")
    value = str(entry.get("value") or "")
    for name in names:
        cands = by_name.get(name, [])
        if not cands:
            issues.append(f"测试方法不存在或已被重命名/删除: {name}")
        elif not any(_method_covers_value(fn, value) for fn in cands):
            issues.append(f"测试方法 {name} 未包含值 {value!r} 与有效断言")
    return issues


def evaluate_state_matrix(entries: dict | None = None) -> list[MatrixCell]:
    entries = STATE_COVERAGE if entries is None else entries
    cells: list[MatrixCell] = []
    for key in sorted(entries):
        e = entries[key]
        tf = ROOT / e["test_file"] if e.get("test_file") else None
        txt = tf.read_text(encoding="utf-8") if tf is not None and tf.is_file() else None
        issues = state_entry_issues(e, txt)
        detail = "; ".join(issues) if issues else f"由 {e.get('test_file')} 的 {list(e.get('test_names') or ())} 覆盖"
        cells.append(MatrixCell("state", key, "状态迁移与分桶测试", "block", "pass" if not issues else "missing", detail))
    for key, reason in manifest_code_gaps(entries, code_state_entries()):
        cells.append(MatrixCell("state", key, "清单与代码状态分桶双向一致", "block", "fail", reason))
    return cells


def block_failures(cells) -> list[str]:
    return [f"{c.subject} / {c.dimension} [{c.result}]: {c.detail}" for c in cells if c.grade == "block" and c.result != "pass"]


class StateCoverageMatrixTests(unittest.TestCase):
    def test_manifest_covers_all_code_states_and_buckets(self):
        code = code_state_entries()
        self.assertEqual(set(STATE_COVERAGE), set(code))
        self.assertEqual(manifest_code_gaps(STATE_COVERAGE, code), [])
        fails = block_failures(evaluate_state_matrix())
        self.assertEqual(fails, [], "\n".join(fails))

    def test_self_test_unregistered_code_or_stale_manifest_red(self):
        code = code_state_entries()
        sample_code_key = next(iter(code))
        shrunk = {k: v for k, v in STATE_COVERAGE.items() if k != sample_code_key}
        gaps = manifest_code_gaps(shrunk, code)
        self.assertTrue(any(k == sample_code_key for k, _ in gaps), gaps)
        extra = dict(STATE_COVERAGE)
        extra["task:nonexistent_state_053"] = {"domain": "task", "value": "nonexistent_state_053", "maps_to": "queued"}
        extra_gaps = manifest_code_gaps(extra, code)
        self.assertTrue(any(k == "task:nonexistent_state_053" for k, _ in extra_gaps), extra_gaps)
        cells = evaluate_state_matrix(extra)
        msgs = [f"{c.subject}: {c.detail}" for c in cells if c.grade == "block" and c.result != "pass"]
        self.assertTrue(any("task:nonexistent_state_053" in m for m in msgs), msgs)
        mismatch = dict(STATE_COVERAGE)
        first_task = next(k for k, e in STATE_COVERAGE.items() if e["domain"] == "task")
        bad = dict(STATE_COVERAGE[first_task])
        bad["maps_to"] = "wrong_run_status"
        mismatch[first_task] = bad
        self.assertTrue(any("maps_to" in r for k, r in manifest_code_gaps(mismatch, code) if k == first_task))

    def test_self_test_missing_method_or_valueless_assertion_turns_red(self):
        src = '''
import unittest
class T(unittest.TestCase):
    def test_one(self):
        self.assertEqual("running", "running")
'''
        e = {"domain": "run", "value": "running", "test_file": "fake.py", "test_names": ("test_one", "test_gone")}
        issues = state_entry_issues(e, src)
        self.assertTrue(any("test_gone" in s for s in issues), issues)
        # test_one 只做字面量自比较 assertEqual("running","running") -> 空壳断言必须判红
        self.assertTrue(any("test_one" in s for s in issues), issues)
        real_src = src.replace('self.assertEqual("running", "running")', 'self.assertEqual(row["status"], "running")')
        self.assertFalse(any("test_one" in s for s in state_entry_issues(e, real_src)), "非自比较断言应通过")
        e_bad_val = {"domain": "run", "value": "queued", "test_file": "fake.py", "test_names": ("test_one",)}
        issues2 = state_entry_issues(e_bad_val, src)
        self.assertTrue(any("test_one" in s and "queued" in s for s in issues2), issues2)
        self.assertTrue(state_entry_issues(e, None))


if __name__ == "__main__":
    unittest.main()
