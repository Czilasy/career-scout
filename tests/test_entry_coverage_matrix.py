"""Spec 053 T051/T054：入口轴双向覆盖守卫（清单 ↔ 代码 ↔ 可见性/可点性测试）。

纯静态读取清单与测试源码，不修改产品文件；任何 block 格非 pass 即判红。
"""

from __future__ import annotations

import pathlib
import re
import unittest
from dataclasses import dataclass

from tests.coverage_manifests.entries import ENTRIES

ROOT = pathlib.Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class MatrixCell:
    axis: str
    subject: str
    dimension: str
    grade: str
    result: str
    detail: str


def _kind_of(path: pathlib.Path) -> str:
    return "drawer" if path.name.endswith("Drawer.vue") else ("dialog" if path.name.endswith("Dialog.vue") else "view")


def discover_code_entries() -> dict[str, dict]:
    """按固定口径从代码目录与 App.vue 按钮发现全部入口（不依赖清单）。"""
    out: dict[str, dict] = {}
    views = sorted((ROOT / "webui/src/views").rglob("*.vue"))
    comps = sorted(p for p in (ROOT / "webui/src/components").rglob("*.vue")
                   if p.name.endswith("Dialog.vue") or p.name.endswith("Drawer.vue"))
    for p in views + comps:
        rel = p.relative_to(ROOT).as_posix()
        out[f"component:{rel}"] = {"kind": _kind_of(p), "source": rel}
    app_text = (ROOT / "webui/src/App.vue").read_text(encoding="utf-8")
    for tid in sorted(set(re.findall(r'<button\b[^>]*?\sdata-testid="([^"]+)"', app_text))):
        out[f"button:{tid}"] = {"kind": "button", "source": "webui/src/App.vue", "testid": tid}
    return out


def manifest_code_gaps(manifest: dict, code_entries: dict) -> list[tuple[str, str]]:
    """返回 ``(entry_key, reason)``：清单有代码无、代码有清单无、元数据不一致。"""
    gaps: list[tuple[str, str]] = []
    for k in sorted(set(manifest) - set(code_entries)):
        gaps.append((k, "清单已登记但代码中不存在该入口（须补代码或从清单移除）"))
    for k in sorted(set(code_entries) - set(manifest)):
        gaps.append((k, "代码中存在该入口但入口清单未登记"))
    for k in sorted(set(manifest) & set(code_entries)):
        m, c = manifest[k], code_entries[k]
        for field in ("kind", "source", "testid"):
            if field in c and m.get(field) != c.get(field):
                gaps.append((k, f"清单字段 {field}={m.get(field)!r} 与代码发现 {c.get(field)!r} 不一致"))
    return gaps


def extract_it_bodies(text: str) -> list[str]:
    """纯静态提取 ``it(...)`` 回调块文本（跳过字符串/模板/注释后花括号配平）。"""
    out: list[str] = []
    n = len(text)
    for m in re.finditer(r"\b(?:it|test)(?:\.\w+)?\s*\(", text):
        arrow = text.find("=>", text.index("(", m.start()))
        if arrow < 0:
            continue
        j = arrow + 2
        while j < n and text[j] in " \t\r\n":
            j += 1
        if j >= n or text[j] != "{":
            continue
        depth, quote, i = 0, None, j
        while i < n:
            ch = text[i]
            if quote:
                if ch == "\\":
                    i += 2; continue
                if ch == quote: quote = None
            else:
                if ch in ('"', "'", "`"):
                    quote = ch
                elif ch == "/" and i + 1 < n and text[i + 1] == "/":
                    i = text.find("\n", i); i = i if i >= 0 else n
                    continue
                elif ch == "/" and i + 1 < n and text[i + 1] == "*":
                    ec = text.find("*/", i + 2)
                    i = ec + 2 if ec >= 0 else n
                    continue
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        out.append(text[j:i + 1])
                        break
            i += 1
    return out


def _strip_js_comments(text: str) -> str:
    return re.sub(r"""(['"`])(?:\\.|(?!\1).)*\1|/\*[\s\S]*?\*/|//[^\n]*""", lambda m: m.group(0) if m.group(1) else " ", text)


def _has_click_near_marker(block: str, markers: tuple[str, ...]) -> bool:
    for m in re.finditer(r"\.trigger\(\s*['\"]click", block):
        start = max(block.rfind(";", 0, m.start()), block.rfind("{", 0, m.start())) + 1
        end = block.find(";", m.end()); hay = block[start:end if end != -1 else m.end()]
        for var in set(re.findall(r"\b([A-Za-z_$][\w$]*)\b", hay)):
            for am in re.finditer(rf"(?:const|let|var)\s+{re.escape(var)}\s*=([^;]+);", block):
                hay += " " + am.group(1)
        post = block[m.end():]
        if (any(mk in hay for mk in markers) or any(mk in post for mk in markers)) and "expect(" in post:
            return True
    return False


def entry_issues(entry: dict, test_text: str | None) -> list[str]:
    """核对单个入口的测试文件是否真的挂载了对象并断言了可见性与点击行为。"""
    if test_text is None:
        return [f"测试文件不存在: {entry.get('test_file')}"]
    issues: list[str] = []
    mount_pat = r"(?:mount|shallowMount)\s*\(\s*App\b" if entry["kind"] == "button" else None
    if entry["kind"] == "button":
        if "App.vue" not in test_text or not re.search(mount_pat or "", test_text): issues.append("测试文件未挂载 App.vue")
    else:
        basename = entry["source"].split("/")[-1]
        stem = basename[:-4]
        if basename not in test_text or not re.search(rf"(?:mount|shallowMount)\s*\(\s*{re.escape(stem)}\b", test_text):
            issues.append(f"测试文件未导入并挂载被测组件 {basename}")
    its = [_strip_js_comments(b) for b in extract_it_bodies(test_text)]
    vis_ok = any(any(m in b for m in entry["visible_markers"]) and "expect(" in b for b in its)
    clk_ok = any(_has_click_near_marker(b, tuple(entry["click_markers"])) for b in its)
    if not vis_ok:
        issues.append(f"缺少可见性测试块（markers={list(entry['visible_markers'])}）")
    if not clk_ok:
        issues.append(f"缺少可点性点击测试块（markers={list(entry['click_markers'])}）")
    return issues


def evaluate_entry_matrix(entries: dict | None = None) -> list[MatrixCell]:
    entries = ENTRIES if entries is None else entries
    code_entries = discover_code_entries()
    cells: list[MatrixCell] = []
    for key in sorted(entries):
        e = entries[key]
        tf = ROOT / e["test_file"]
        txt = tf.read_text(encoding="utf-8") if tf.is_file() else None
        issues = entry_issues(e, txt)
        cells.append(MatrixCell(
            "entry", key, "可见性与可点性测试", "block",
            "pass" if not issues else "missing", "; ".join(issues) if issues else f"由 {e['test_file']} 覆盖",
        ))
    for key, reason in manifest_code_gaps(entries, code_entries):
        cells.append(MatrixCell("entry", key, "清单与代码双向一致", "block", "fail", reason))
    return cells


def block_failures(cells) -> list[str]:
    return [f"{c.subject} / {c.dimension} [{c.result}]: {c.detail}" for c in cells if c.grade == "block" and c.result != "pass"]


class EntryCoverageMatrixTests(unittest.TestCase):
    def test_manifest_matches_code_bidirectionally_and_all_entries_covered(self):
        self.assertEqual(manifest_code_gaps(ENTRIES, discover_code_entries()), [])
        self.assertGreater(len(ENTRIES), 0)
        fails = block_failures(evaluate_entry_matrix())
        self.assertEqual(fails, [], "\n".join(fails))

    def test_self_test_extra_manifest_and_missing_manifest_both_caught(self):
        code = discover_code_entries()
        extra = dict(ENTRIES)
        extra["button:nonexistent-entry"] = {"kind": "button", "source": "webui/src/App.vue", "testid": "nonexistent-entry"}
        gaps = manifest_code_gaps(extra, code)
        self.assertTrue(any(k == "button:nonexistent-entry" for k, _ in gaps), gaps)
        missing = {k: v for k, v in ENTRIES.items() if k != next(iter(ENTRIES))}
        dropped_key = next(k for k in ENTRIES if k not in missing)
        self.assertTrue(any(k == dropped_key for k, _ in manifest_code_gaps(missing, code)))
        cell_texts = "\n".join(f"{c.subject}: {c.detail}" for c in evaluate_entry_matrix(missing) if c.dimension == "清单与代码双向一致")
        self.assertIn(dropped_key, cell_texts)

    def test_self_test_missing_visibility_or_click_or_stale_file_turns_red(self):
        key = next(k for k, e in ENTRIES.items() if e["kind"] != "button")
        entry = ENTRIES[key]
        self.assertTrue(entry_issues(entry, None))
        hollow_src = f'import X from "../{entry["source"].split("/")[-1]}"; it("only source name", () => {{ mount({entry["source"].split("/")[-1][:-4]}); }});'
        hollow_issues = entry_issues(entry, hollow_src)
        self.assertTrue(any("可见性" in s for s in hollow_issues))
        self.assertTrue(any("可点性" in s for s in hollow_issues))
        btn = next(e for e in ENTRIES.values() if e["kind"] == "button")
        btn_hollow = f'import App from "../App.vue"; mount(App); it("only renders", () => {{ expect(w.find("[data-testid=\\"{btn["testid"]}\\"]")).toBeTruthy(); }});'
        btn_issues = entry_issues(btn, btn_hollow)
        self.assertEqual(len(btn_issues), 1)
        self.assertIn("可点性", btn_issues[0])


if __name__ == "__main__":
    unittest.main()
