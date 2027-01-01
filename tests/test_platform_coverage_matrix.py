"""Spec 053 T050/T054：平台轴 15 维覆盖矩阵（阻断 / 报告 / 棘轮三级）。

只读产品注册表与快照/前端注册文件，不修改产品文件。阻断格全 pass 才通过，
报告格不判红，棘轮格结果记 baseline 并与 baselines 比对；维度名固定 15 个。
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import inspect
import json
import pathlib
import re
import sys
import tempfile
import time
import unittest
from dataclasses import dataclass
from unittest import mock

from tests.coverage_manifests import baselines
from tests.test_architecture_boundaries import trunk_ratchet_violations
from webui import platform_specs, platforms
from webui.platform_input_adapter import resolve_platform_input_adapter
from webui.ai_platform_adapter import resolve_platform_ai_adapter
from webui.platforms_schema import DEFAULT_PLATFORM

ROOT = pathlib.Path(__file__).resolve().parents[1]
COMMON_FILTER_FIELDS = frozenset({"salary", "experience", "degree", "industry", "scale", "recruiter_activity"})
DIMENSIONS: tuple[str, ...] = (
    "01平台身份唯一", "02输入适配器可加载", "03AI适配器可加载", "04抓取源可构建",
    "05迁移模块已登记", "06非零迁移版本号唯一", "07去重对手存在且不指向自己",
    "08快照专属键一致", "09快照文件存在且可解析", "10打包已收集该平台数据文件",
    "11前后端平台列表一致", "12前端筛选标签均在该平台合法选项内",
    "13新平台已登记URL规范化", "14树干不出现平台名", "15树干不出现私有码值",
)

@dataclass(frozen=True)
class MatrixCell:
    axis: str
    subject: str
    dimension: str
    grade: str
    result: str
    detail: str

def _factory_module(path: str) -> str:
    return str(path or "").partition(":")[0].strip()

def trunk_static_imports() -> set[str]:
    mods: set[str] = set()
    for p in (ROOT / "webui").glob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8", errors="replace"))):
            if isinstance(n, ast.Import):
                mods.update(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module:
                mods.add(n.module)
                mods.update(f"{n.module}.{a.name}" for a in n.names)
    return mods

def city_snapshot_rel(spec: platform_specs.PlatformSpec) -> str:
    snap = spec.snapshot_key or spec.key
    candidate = f"data/{snap}_city_codes.json"
    if not (ROOT / candidate).is_file() and spec.key == DEFAULT_PLATFORM:
        return "data/city_codes.json"
    return candidate

def lazy_packaging_modules(specs, static_imports: set[str] | None = None) -> list[str]:
    statics = trunk_static_imports() if static_imports is None else static_imports
    out: dict[str, None] = {}
    for spec in specs:
        for m in (
            _factory_module(spec.input_adapter_factory), _factory_module(spec.ai_adapter_factory),
            _factory_module(spec.source_factory), str(spec.migration_module or "").strip(),
        ):
            if m and m not in statics:
                out[m] = None
    return list(out)

def missing_packaging_entries(specs, pyproject_text: str, spec_texts: dict[str, str]) -> list[str]:
    """按注册表逐平台核对打包声明是否收集了对应快照与懒加载模块；返回缺失项说明。"""
    missing: list[str] = []
    for spec in specs:
        city_rel = city_snapshot_rel(spec)
        filter_rel = f"data/{spec.snapshot_key or spec.key}_filter_options.json"
        has_filter = (ROOT / filter_rel).is_file()
        if has_filter and filter_rel not in pyproject_text:
            missing.append(f"pyproject 缺 {filter_rel}")
        for label, text in spec_texts.items():
            for rel in ([city_rel, filter_rel] if has_filter else [city_rel]):
                if rel.split("/")[-1] not in text:
                    missing.append(f"{label} 缺 {rel.split('/')[-1]}（平台 {spec.key}）")
    for mod in lazy_packaging_modules(specs):
        for label, text in spec_texts.items():
            if mod not in text:
                missing.append(f"{label} hiddenimports 缺 {mod}")
    return missing

def _ts_platform_keys(registry_ts: str) -> list[str]:
    m = re.search(r"export const PLATFORM_KEYS\s*=\s*\[([^\]]+)\]", registry_ts)
    return re.findall(r'["\']([^"\']+)["\']', m.group(1)) if m else []

def _ts_object_keys(ts_text: str, export_name: str) -> list[str]:
    m = re.search(rf"export const {export_name}\b[\s\S]*?=\s*\{{(.*?)\n\}}", ts_text, re.S)
    return re.findall(r"^\s*(\w+)\s*:", m.group(1), re.M) if m else []

def _brace_end(text: str, start: int) -> int:
    depth, quote, i = 0, None, start
    while i < len(text):
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in ('"', "'", "`"):
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1

def _mapping_targets(ts_text: str, mapping_name: str) -> dict[str, list[str]]:
    m = re.search(rf"export const {mapping_name}\b[\s\S]*?=\s*\{{", ts_text)
    if not m:
        return {}
    start = ts_text.index("{", m.start())
    end = _brace_end(ts_text, start)
    inner = ts_text[start + 1:end] if end > start else ""
    out: dict[str, list[str]] = {}
    for fm in re.finditer(r"(\w+)\s*:\s*\{", inner):
        bstart = inner.index("{", fm.start())
        bend = _brace_end(inner, bstart)
        if bend < 0:
            continue
        labels = [lb for arr in re.findall(r"\[([^\]]*)\]", inner[bstart + 1:bend]) for lb in re.findall(r'"([^"]+)"', arr)]
        out[fm.group(1)] = labels
    return out

def _cell(spec_key: str, idx: int, grade: str, ok: bool, detail: str, *, result: str | None = None) -> MatrixCell:
    r = result if result is not None else ("pass" if ok else "fail")
    return MatrixCell("platform", spec_key, DIMENSIONS[idx], grade, r, detail)

def _ensure_registered(key: str, spec) -> None:
    try:
        platforms.get_platform(key)
        return
    except Exception:
        pass
    if importlib.util.find_spec(spec.registration_module) is not None:
        importlib.import_module(spec.registration_module)

def _platform_data_filenames(snap: str, data_meta: dict[str, dict]) -> list[str]:
    city = "city_codes.json" if snap == DEFAULT_PLATFORM and f"{snap}_city_codes.json" not in data_meta else f"{snap}_city_codes.json"
    out = {city}
    for fname, meta in data_meta.items():
        if fname.startswith(f"{snap}_") or (isinstance(meta, dict) and meta.get("platform") == snap):
            out.add(fname)
    return sorted(out)

def _eval_dimension(idx: int, spec, ctx: dict) -> MatrixCell:
    key = spec.key
    specs, keys = ctx["specs"], [s.key for s in ctx["specs"]]
    snap = spec.snapshot_key or spec.key

    if idx == 0:
        ok = keys.count(key) == 1 and [s.default_cdp_port for s in specs].count(spec.default_cdp_port) == 1
        ok = ok and [s.snapshot_key or s.key for s in specs].count(snap) == 1
        return _cell(key, idx, "block", ok, f"key={key} 次数={keys.count(key)}，端口={spec.default_cdp_port}，快照键={snap}")
    if idx == 1:
        if spec.input_adapter_factory:
            obj = platform_specs.load_factory(spec.input_adapter_factory)
            ok = obj is not None and callable(getattr(obj, "compute_input_hash", None))
            return _cell(key, idx, "block", ok, f"input_adapter_factory 加载结果 {type(obj).__name__}")
        obj = resolve_platform_input_adapter(key)
        return _cell(key, idx, "block", obj is not None, f"内置输入适配器 {type(obj).__name__}")
    if idx == 2:
        if spec.ai_adapter_factory:
            obj = platform_specs.load_factory(spec.ai_adapter_factory)
            obj = obj() if isinstance(obj, type) else obj
        else:
            obj = resolve_platform_ai_adapter(key)
        ok = obj is not None and callable(getattr(obj, "value_code", None))
        return _cell(key, idx, "block", ok, f"AI 适配器 {type(obj).__name__} value_code 可调用")
    if idx == 3:
        factory = platform_specs.load_factory(spec.source_factory)
        if factory is None:
            return _cell(key, idx, "block", False, "source_factory 为空，无法加载抓取源工厂")
        from webui.source import BossCdpSource

        with tempfile.TemporaryDirectory(prefix="cs_matrix_src_") as tmp:
            pool = {
                "store": None, "run_id": "matrix-probe", "browser_account": "matrix-probe-acct",
                "cdp_port": int(spec.default_cdp_port), "profile_key": f"{key}:matrix-probe-acct",
                "source_class": BossCdpSource, "python_executable": sys.executable,
                "artifact_root": tmp, "in_process": True, "default_port": int(spec.default_cdp_port),
            }
            params = inspect.signature(factory).parameters
            kwargs = {k: v for k, v in pool.items() if k in params}
            missing_req = [k for k, p in params.items() if p.default is inspect.Parameter.empty and k not in kwargs and p.kind in (p.KEYWORD_ONLY, p.POSITIONAL_OR_KEYWORD)]
            if missing_req:
                return _cell(key, idx, "block", False, f"source 工厂未覆盖必需参数 {missing_req}")
            src = factory(**kwargs)
        ok = src is not None and callable(getattr(src, "fetch_list", None))
        return _cell(key, idx, "block", ok, f"抓取源工厂构造实例 {type(src).__name__}，fetch_list 可调用={ok}")
    if idx == 4:
        if int(spec.migration_version or 0) == 0 and not spec.migration_module:
            return _cell(key, idx, "block", True, "migration_version=0 表示无独立迁移（非缺失）")
        if not spec.migration_module or not importlib.util.find_spec(spec.migration_module):
            return _cell(key, idx, "block", False, f"迁移模块未找到: {spec.migration_module!r}")
        mod = importlib.import_module(spec.migration_module)
        from webui.platform_migrations import MIGRATION_ENTRY

        fn = getattr(mod, MIGRATION_ENTRY, None)
        return _cell(key, idx, "block", callable(fn), f"迁移模块 {spec.migration_module} 入口 {MIGRATION_ENTRY} callable={callable(fn)}")
    if idx == 5:
        nz = [int(s.migration_version) for s in specs if int(s.migration_version or 0) != 0]
        v = int(spec.migration_version or 0)
        return _cell(key, idx, "block", v == 0 or nz.count(v) == 1, f"migration_version={v}，非零版本计数={nz.count(v)}")
    if idx == 6:
        peers = tuple(spec.dedupe_peers or ())
        bad = [p for p in peers if p == key or p not in keys]
        return _cell(key, idx, "block", bool(peers) and not bad, f"dedupe_peers={list(peers)} 非法对手={bad}")
    if idx == 7:
        _ensure_registered(key, spec)
        non_common = set(platforms.get_platform(key).filter_schema.field_keys()) - COMMON_FILTER_FIELDS
        return _cell(key, idx, "block", set(spec.exclusive_keys) == non_common and bool(snap),
                     f"exclusive_keys={sorted(spec.exclusive_keys)} 对照非公共字段={sorted(non_common)}")
    if idx == 8:
        rel = city_snapshot_rel(spec)
        path = ROOT / rel
        if not path.is_file():
            return _cell(key, idx, "block", False, f"城市码快照文件不存在: {rel}")
        data = json.loads(path.read_text(encoding="utf-8"))
        cities = data.get("cities") if isinstance(data, dict) else None
        ok = isinstance(cities, (list, dict)) and len(cities) > 0
        return _cell(key, idx, "block", ok, f"{rel} 可解析，cities 数量={len(cities) if cities is not None else 0}")
    if idx == 9:
        expected = _platform_data_filenames(snap, ctx["data_meta"])
        win_t, mac_t = ctx["spec_texts"]
        missing = [fn for fn in expected if fn not in win_t or fn not in mac_t]
        return _cell(key, idx, "block", not missing, f"应收集数据文件={expected}，未在两个 .spec 齐收集={missing}")
    if idx == 10:
        ts_keys = ctx["ts_platform_keys"]
        ok = key in ts_keys and keys.count(key) == 1 and ts_keys.count(key) == 1 and set(ts_keys) <= set(keys)
        return _cell(key, idx, "block", ok, f"后端平台列表={sorted(set(keys))}，前端 PLATFORM_KEYS={ts_keys}")
    if idx == 11:
        has_snapshot = (ROOT / "data" / f"{snap}_filter_options.json").is_file()
        grade = "block" if has_snapshot else "report"
        mp = ctx["mappings"].get(key)
        _ensure_registered(key, spec)
        reg = platforms.get_platform(key)
        if mp is None:
            ok = all(len(f.option_values()) == len(set(f.option_values())) for f in reg.filter_schema.fields)
            return _cell(key, idx, grade, ok, "无独立前端 filterMapping 快照（报告项），后端 schema 选项唯一性通过" if ok else "后端 schema 选项有重复值")
        bad = [f"{fkey}:{lb}" for fkey, labels in mp.items()
               for lb in labels
               if reg.filter_schema.get_field(fkey) is None or lb not in {o.label for o in reg.filter_schema.get_field(fkey).options}]
        return _cell(key, idx, grade, not bad, f"前端映射字段数={len(mp)}，超出该平台合法选项的标签={bad[:8]}")
    if idx == 12:
        fe_ok = (key in ctx["ts_url_norm_keys"]) or (f'platform === "{key}"' in ctx["job_feedback_ts"]) or (key == DEFAULT_PLATFORM and f'platform !== "{key}"' in ctx["job_feedback_ts"])
        _ensure_registered(key, spec)
        try:
            reg = platforms.get_platform(key)
        except Exception:
            return _cell(key, idx, "block", False, f"平台 {key} 未在后端注册，前端 URL 归一登记={fe_ok}")
        if not callable(getattr(reg, "normalize_job_url", None)):
            return _cell(key, idx, "block", False, "后端注册项未提供 normalize_job_url")
        try:
            rejected = reg.normalize_job_url("https://non-platform-domain.invalid/job/1") == ""
        except Exception:
            rejected = True
        return _cell(key, idx, "block", fe_ok and rejected, f"前端 URL 归一登记={fe_ok}，后端非本平台 URL 拒绝={rejected}")
    if idx == 13:
        viols = trunk_ratchet_violations()
        return _cell(key, idx, "ratchet", True, "树干平台名逐文件棘轮基线内（0 违规）" if not viols else f"超基线: {viols[:5]}", result="baseline")
    if idx == 14:
        tokens = tuple(baselines.TRUNK_PRIVATE_CODE_TOKENS.get(key, ()))
        hits = [rel for rel, txt in ctx["trunk_texts"].items()
                if not any(w in rel for w in baselines.PRIVATE_CODE_WHITELIST)
                and any(tok in txt for tok in tokens)]
        return _cell(key, idx, "report", not hits, f"私有码值白名单收敛后命中树干文件数={len(hits)}（报告项不阻断）", result="pass" if not hits else "fail")
def evaluate_platform_matrix(specs=None) -> list[MatrixCell]:
    """评估平台轴矩阵；``specs`` 为 None 时调用时动态读取 ``platform_specs.PLATFORM_SPECS``。"""
    specs = tuple(platform_specs.PLATFORM_SPECS if specs is None else specs)
    data_meta: dict[str, dict] = {}
    for p in sorted((ROOT / "data").glob("*.json")):
        try:
            data_meta[p.name] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            data_meta[p.name] = {}
    excluded = set(baselines.TRUNK_RATCHET_EXCLUDED_FILES)
    trunk_texts = {
        p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8", errors="replace")
        for p in sorted((ROOT / "webui").glob("*.py")) if p.relative_to(ROOT).as_posix() not in excluded
    }
    registry_ts = (ROOT / "webui/src/platformRegistry.ts").read_text(encoding="utf-8")
    ts_branch_keys = set(_ts_object_keys(registry_ts, "PLATFORM_FILTER_BRANCHES"))
    mappings = {}
    for key in ts_branch_keys:
        mp = ROOT / "webui/src" / key / "filterMapping.ts"
        if mp.is_file():
            mappings[key] = _mapping_targets(mp.read_text(encoding="utf-8"), f"{key.upper()}_MAPPING")
    spec_texts = tuple((ROOT / "packaging" / n).read_text(encoding="utf-8") for n in ("career_scout.spec", "career_scout_macos.spec"))
    ctx = {
        "specs": specs, "data_meta": data_meta, "spec_texts": spec_texts,
        "ts_platform_keys": _ts_platform_keys(registry_ts), "mappings": mappings,
        "ts_url_norm_keys": set(_ts_object_keys(registry_ts, "PLATFORM_URL_NORMALIZERS")),
        "job_feedback_ts": (ROOT / "webui/src/jobFeedback.ts").read_text(encoding="utf-8"),
        "trunk_texts": trunk_texts,
    }
    cells: list[MatrixCell] = []
    for spec in specs:
        for idx in range(15):
            try:
                cells.append(_eval_dimension(idx, spec, ctx))
            except Exception as exc:
                dim = DIMENSIONS[idx]
                if idx == 13:
                    cells.append(MatrixCell("platform", spec.key, dim, "ratchet", "baseline", f"评估异常: {exc}"))
                    continue
                if idx == 14:
                    grade = "report"
                elif idx == 11:
                    snap_k = spec.snapshot_key or spec.key
                    grade = "block" if (ROOT / "data" / f"{snap_k}_filter_options.json").is_file() else "report"
                else:
                    grade = "block"
                cells.append(MatrixCell("platform", spec.key, dim, grade, "fail", f"{type(exc).__name__}: {exc}"))
        rel = city_snapshot_rel(spec)
        p = ROOT / rel
        src_ok = v_ok = False
        if p.is_file():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                src_ok, v_ok = bool(d.get("source")), bool(d.get("verified_at"))
            except Exception:
                pass
        r_src = "pass" if (src_ok and v_ok) else "fail"
        cells.append(MatrixCell("platform", spec.key, DIMENSIONS[8], "report", r_src, f"城市码来源子检查（报告项）：source={src_ok} verified_at={v_ok}（{rel}）"))
    return cells

def block_failures(cells) -> list[str]:
    return [f"{c.subject} / {c.dimension} [{c.result}]: {c.detail}" for c in cells if c.grade == "block" and c.result != "pass"]

class PlatformCoverageMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cells = evaluate_platform_matrix()

    def test_dimensions_fixed_at_fifteen(self):
        self.assertEqual((len(DIMENSIONS), len(set(DIMENSIONS))), (15, 15))
        self.assertEqual(set(_ts_platform_keys((ROOT / "webui/src/platformRegistry.ts").read_text(encoding="utf-8"))), {s.key for s in platform_specs.PLATFORM_SPECS})
        self.assertEqual(({c.dimension for c in self.cells if c.grade != "report"}, {c.dimension for c in self.cells}), (set(DIMENSIONS[:-1]), set(DIMENSIONS)))

    def test_all_platforms_block_cells_green_and_shape(self):
        expected_keys = {s.key for s in platform_specs.PLATFORM_SPECS}
        self.assertEqual({c.subject for c in self.cells}, expected_keys)
        self.assertEqual(len([c for c in self.cells if c.grade != "report"]), sum(14 if (ROOT / "data" / f"{s.snapshot_key or s.key}_filter_options.json").is_file() else 13 for s in platform_specs.PLATFORM_SPECS))
        for k in expected_keys:
            self.assertEqual({c.dimension for c in self.cells if c.subject == k}, set(DIMENSIONS))
        fails = block_failures(self.cells)
        self.assertEqual(fails, [], "\n".join(fails))

    def test_grades_ratchet_and_report_debt_registered(self):
        for c in self.cells:
            self.assertIn(c.grade, ("block", "report", "ratchet"))
            self.assertIn(c.result, ("pass", "fail", "missing", "baseline"))
            self.assertTrue(c.detail)
        ratchet = [c for c in self.cells if c.grade == "ratchet"]
        self.assertEqual(len(ratchet), len(platform_specs.PLATFORM_SPECS))
        self.assertTrue(all(c.result == "baseline" for c in ratchet))
        self.assertEqual(trunk_ratchet_violations(), [])
        report_dims = {c.dimension for c in self.cells if c.grade == "report"}
        for expected in (DIMENSIONS[8], DIMENSIONS[11], DIMENSIONS[14]):
            self.assertIn(expected, report_dims)
        self.assertGreaterEqual(len(baselines.PLATFORM_REPORT_DEBT), 3)

    def test_fake_platform_in_process_substitution_turns_red_within_10s_and_recovers(self):
        fake = platform_specs.PlatformSpec(
            key="fakeplat053", display_name="假平台053", short_label="假053", default_cdp_port=19397,
            profile_suffix=".fakeplat053", registration_module="webui.platforms_fakeplat053",
        )
        t0 = time.monotonic()
        mixed = evaluate_platform_matrix(tuple(platform_specs.PLATFORM_SPECS) + (fake,))
        self.assertLess(time.monotonic() - t0, 10.0, "矩阵评估耗时超 10s")
        fails = block_failures(mixed)
        self.assertTrue(fails, "假平台未做任何补齐时矩阵未报红")
        failed_dims = {c.dimension for c in mixed if c.subject == "fakeplat053" and c.grade == "block" and c.result != "pass"}
        for idx in (1, 2, 3, 6, 8, 9, 12):
            self.assertIn(DIMENSIONS[idx], failed_dims, f"假平台缺格未含维度 {DIMENSIONS[idx]}")
        self.assertTrue(all(f.split(" / ")[1].split(" [")[0] in DIMENSIONS for f in fails))
        orig_keys = {s.key for s in platform_specs.PLATFORM_SPECS}
        self.assertEqual([f for f in fails if any(f.startswith(k + " ") for k in orig_keys)], [])
        with mock.patch.object(platform_specs, "PLATFORM_SPECS", tuple(platform_specs.PLATFORM_SPECS) + (fake,)):
            self.assertTrue(any("fakeplat053" in f for f in block_failures(evaluate_platform_matrix())))
        self.assertEqual(block_failures(evaluate_platform_matrix()), [])

    def test_source_snapshot_derivation_for_new_platform(self):
        fake = platform_specs.PlatformSpec(
            key="fakepkg", display_name="假包", short_label="包", default_cdp_port=19396,
            profile_suffix=".fakepkg", registration_module="webui.platforms_fakepkg",
            snapshot_key="fakepkg", source_factory="webui.fakepkg.source:make_fake_source",
            migration_module="webui.fakepkg_migration",
        )
        self.assertEqual(city_snapshot_rel(fake), "data/fakepkg_city_codes.json")
        mods = lazy_packaging_modules((fake,), static_imports=set())
        self.assertIn("webui.fakepkg.source", mods)
        self.assertIn("webui.fakepkg_migration", mods)

if __name__ == "__main__":
    unittest.main()
