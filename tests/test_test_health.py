"""Spec 053 T053/T054：测试自身四类健康守卫（孤儿、恒跳过、空壳断言、无上限超时）。
纯 AST 静态扫描 ``tests/**/test*.py`` 与模块文件；用 ``find_spec`` 解析模块位置，
从不 import 被测模块，不创建任何文件。存量由 ``baselines.TEST_HEALTH_BASELINES``
以「只降不升」多重集棘轮收敛，新增任一条立即判红。
"""
from __future__ import annotations
import ast
import importlib.util
import pathlib
import re
import textwrap
import time
import unittest
from collections import Counter, deque
from tests.coverage_manifests import baselines
ROOT = pathlib.Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT
CATEGORIES = ('orphan', 'always_skipped', 'hollow_assertion', 'no_timeout_calls')
_DEF_RE = re.compile(r'(?m)^[ \t]*(?:async[ \t]+)?def[ \t]+(\w+)|^[ \t]*class[ \t]+(\w+)')
_FROM_RE = re.compile(r'(?ms)^[ \t]*from[ \t]+[\w.]+[ \t]+import[ \t]+(?:\(([^)]*)\)|([^\n]*(?:\\\n[^\n]*)*))')
_IMPORT_RE = re.compile(r'(?m)^[ \t]*import[ \t]+(.+)$')
_ASSIGN_RE = re.compile(r'(?m)^[ \t]*([A-Za-z_]\w*(?:[ \t]*,[ \t]*[A-Za-z_]\w*)*)[ \t]*(?::[^=\n]+)?=')
_ANNONLY_RE = re.compile(r'(?m)^[ \t]*([A-Za-z_]\w*)[ \t]*:[^=\n]+$')
_DYN_RE = re.compile(r'(?m)^[ \t]*(?:async[ \t]+)?def[ \t]+__getattr__\b')
def _regex_symbols(src: str) -> tuple[set[str], bool]:
    """源码词法级导出符号提取（比整文件 ast.parse 快一个量级；只多收不漏收）。"""
    work = src.replace(';', '\n')
    names: set[str] = set()
    for m in _DEF_RE.finditer(work):
        names.add(m.group(1) or m.group(2))
    for m in _FROM_RE.finditer(work):
        body = re.sub(r'#[^\n]*', '', (m.group(1) if m.group(1) is not None else m.group(2)) or '')
        for part in body.replace('\\\n', ' ').replace('(', '').replace(')', '').split(','):
            toks = part.split()
            if toks and toks[0] != '*':
                names.add(toks[-1] if len(toks) >= 3 and toks[-2] == 'as' else toks[0])
    for m in _IMPORT_RE.finditer(work):
        for part in m.group(1).replace('\\', '').split(','):
            toks = part.split()
            if toks:
                names.add(toks[-1] if len(toks) >= 3 and toks[-2] == 'as' else toks[0].split('.')[0])
    for m in _ASSIGN_RE.finditer(work):
        names.update(x.strip() for x in m.group(1).split(',') if x.strip())
    for m in _ANNONLY_RE.finditer(work):
        names.add(m.group(1))
    return names, bool(_DYN_RE.search(work))
def _strip_trivia(stmts: list[ast.stmt]) -> list[ast.stmt]:
    return [st for st in stmts if not isinstance(st, ast.Pass) and (not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant)))]
def _is_zero_const(node: ast.AST, val: object) -> bool:
    return isinstance(node, ast.Constant) and node.value is val
def _swallow_handler(handler: ast.ExceptHandler, try_has_assert: bool) -> bool:
    if not try_has_assert:
        return False
    t = handler.type
    broad_names = {'Exception', 'BaseException', 'AssertionError'}
    catches_broad = (t is None or (isinstance(t, ast.Name) and t.id in broad_names)
                     or (isinstance(t, ast.Tuple) and any(isinstance(e, ast.Name) and e.id in broad_names for e in t.elts)))
    if not catches_broad:
        return False
    body = _strip_trivia(handler.body)
    for st in body:
        if isinstance(st, ast.Raise) or isinstance(st, ast.Assert):
            return False
        if any((isinstance(n, ast.Call) and _is_assert_like(n) for n in ast.walk(st))):
            return False
        if not isinstance(st, (ast.Pass, ast.Continue)):
            return False
    return True
_SUB_VERBS = ('run', 'call', 'check_call', 'check_output')
_NET_VERBS = ('get', 'post', 'put', 'delete', 'patch', 'head', 'options', 'request')
_TIMEOUT_ATTRS = frozenset(('wait', 'join', 'acquire', 'communicate', 'urlopen', *_SUB_VERBS, *_NET_VERBS))
def _attr_chain(node: ast.AST) -> list[str]:
    parts: list[str] = []
    cur = node
    while isinstance(cur, (ast.Attribute, ast.Call)):
        if isinstance(cur, ast.Call):
            cur = cur.func
        else:
            parts.append(cur.attr)
            cur = cur.value
    if isinstance(cur, ast.Name):
        parts.append(cur.id)
    return list(reversed(parts))
def _is_assert_like(node: ast.AST) -> bool:
    if isinstance(node, ast.Assert):
        return True
    if isinstance(node, ast.Call):
        fn = node.func
        if isinstance(fn, ast.Attribute):
            return fn.attr.startswith('assert') or fn.attr in ('fail', 'raises')
        if isinstance(fn, ast.Name):
            return fn.id.lstrip('_').startswith('assert')
    return False
def _has_kw_timeout(call: ast.Call) -> bool:
    kws = {kw.arg for kw in call.keywords if kw.arg is not None}
    kw_t = next((kw.value for kw in call.keywords if kw.arg == 'timeout'), None)
    return ('timeout' in kws and not _is_zero_const(kw_t, None)) or any(kw.arg is None for kw in call.keywords)
def _no_timeout_kind(call: ast.Call, aliases: tuple | None = None) -> str | None:
    fn = call.func
    tf = type(fn)
    sub_mods, sub_fns, req_mods, urlopen_names = aliases or ({'subprocess'}, {}, {'requests'}, {'urlopen'})
    if tf is ast.Name:
        if fn.id not in sub_fns and fn.id not in urlopen_names:
            return None
        is_sub = fn.id in sub_fns and sub_fns[fn.id] in _SUB_VERBS
        if fn.id in sub_fns and not is_sub:
            return None
        return None if _has_kw_timeout(call) else ('nt:subprocess' if is_sub else 'nt:network')
    if tf is not ast.Attribute:
        return None
    last = fn.attr
    if 'mock' in last.lower() or last not in _TIMEOUT_ATTRS:
        return None
    chain = _attr_chain(fn)
    if not chain or any('mock' in s.lower() for s in chain):
        return None
    root = chain[0]
    is_sub = root in sub_mods and last in _SUB_VERBS
    is_net = last == 'urlopen' or (root in req_mods and last in _NET_VERBS)
    has_kw_t = _has_kw_timeout(call)
    if is_sub or is_net:
        return None if has_kw_t else ('nt:subprocess' if is_sub else 'nt:network')
    if last in ('wait', 'join'):
        return None if (has_kw_t or (call.args and not _is_zero_const(call.args[0], None))) else f'nt:{last}'
    if last == 'acquire':
        nonblock = (bool(call.args) and isinstance(call.args[0], ast.Constant) and call.args[0].value is False) or any(
            kw.arg == 'blocking' and isinstance(kw.value, ast.Constant) and kw.value.value is False for kw in call.keywords)
        pos_t = len(call.args) >= 2 and not _is_zero_const(call.args[1], None)
        return None if (nonblock or has_kw_t or pos_t) else 'nt:acquire'
    if last == 'communicate':
        pos_t = len(call.args) >= 2 and not _is_zero_const(call.args[1], None)
        return None if (has_kw_t or pos_t) else 'nt:communicate'
    return None
class _Resolver:
    """按次扫描缓存 find_spec 与目标模块静态符号表，不导入目标模块。"""
    def __init__(self, root: pathlib.Path=PROJECT_ROOT):
        self.root = root
        self._spec_cache: dict[str, object] = {}
        self._sym_cache: dict[str, tuple[set[str], bool, list[str]]] = {}
        self._exists_cache: dict[str, bool] = {}
        self._has_sym_cache: dict[tuple[str, str], bool] = {}
    def spec(self, dotted: str):
        if dotted not in self._spec_cache:
            try:
                self._spec_cache[dotted] = importlib.util.find_spec(dotted)
            except Exception:
                self._spec_cache[dotted] = None
        return self._spec_cache[dotted]
    def module_exists(self, dotted: str) -> bool:
        if dotted not in self._exists_cache:
            rel = self.root / dotted.replace('.', '/') if dotted else None
            self._exists_cache[dotted] = bool(
                dotted and (self.spec(dotted) is not None or (rel is not None and (
                    rel.with_suffix('.py').is_file() or (rel / '__init__.py').is_file())))
            )
        return self._exists_cache[dotted]
    def has_symbol(self, module: str, symbol: str) -> bool:
        ck = (module, symbol)
        if ck not in self._has_sym_cache:
            if module not in self._sym_cache:
                spec = self.spec(module); names, dyn, locs = set(), False, []
                if spec is not None and getattr(spec, 'origin', None) and spec.origin.endswith('.py'):
                    p = pathlib.Path(spec.origin)
                    if p.is_file():
                        try:
                            names, dyn = _regex_symbols(p.read_text(encoding='utf-8', errors='replace'))
                        except Exception:
                            pass
                if spec is not None and spec.submodule_search_locations:
                    locs = [str(p) for p in spec.submodule_search_locations]
                self._sym_cache[module] = (names, dyn, locs)
            names, dyn, locs = self._sym_cache[module]
            ok = symbol in names or dyn
            for d in list(locs) + [str(self.root / module.replace('.', '/'))]:
                if ok:
                    break
                p = pathlib.Path(d)
                ok = (p / f'{symbol}.py').is_file() or (p / symbol / '__init__.py').is_file()
            self._has_sym_cache[ck] = bool(ok)
        return self._has_sym_cache[ck]
_LEAF = frozenset((ast.Constant, ast.Name, ast.Pass, ast.Break, ast.Continue, ast.Load, ast.Store, ast.Del, ast.alias))
def _same_expr(a: ast.AST, b: ast.AST) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is ast.Name:
        return a.id == b.id
    if type(a) is ast.Constant:
        return a.value == b.value
    return ast.dump(a) == ast.dump(b)
def scan_source(rel_path: str, source: str, resolver: _Resolver | None=None, _tree: ast.Module | None=None, stats: dict | None=None) -> dict[str, Counter]:
    """扫描单个测试文件文本；``resolver`` 可注入替身以便纯内存样本自测（单遍上下文遍历，结果口径不变）。"""
    out = {c: Counter() for c in CATEGORIES}
    try:
        tree = _tree if _tree is not None else ast.parse(source)
    except SyntaxError:
        return out
    rel_key = rel_path.replace('\\', '/')
    rel_key = rel_key[6:] if rel_key.startswith('tests/') else rel_key
    rel_key = rel_key[:-3] if rel_key.endswith('.py') else rel_key
    pkg_parts = rel_key.split('/')[:-1]
    sub_mods, sub_fns, req_mods, urlopen_names = {'subprocess'}, {}, {'requests'}, {'urlopen'}
    aliases = (sub_mods, sub_fns, req_mods, urlopen_names)
    res = resolver
    deferred_hollow: list[tuple[ast.AST, list[bool], tuple[str, ...]]] = []
    deferred_try: list[tuple[ast.Try, list[bool], tuple[str, ...]]] = []
    root_ctx = ((), False, (), None, None, ())
    queue: deque[tuple[ast.AST, tuple]] = deque([(tree, root_ctx)])
    popleft = queue.popleft; append = queue.append; iter_children = ast.iter_child_nodes
    def emit(cat: str, qparts: tuple[str, ...], suffix: str) -> None:
        out[cat][f'{rel_key}::{ "." .join(qparts) or "<module>" }::{suffix}'] += 1
    while queue:
        n, ctx = popleft()
        qparts, guarded, try_body_frames, sync_fn, sync_fn_qual, frames = ctx
        nt = type(n)
        if nt is ast.Import:
            for a in n.names:
                if a.name == 'subprocess':
                    sub_mods.add(a.asname or a.name)
                elif a.name == 'requests':
                    req_mods.add(a.asname or a.name)
            if res is not None and not guarded:
                for a in n.names:
                    if a.name.split('.')[0] in ('webui', 'scripts', 'tests') and not res.module_exists(a.name):
                        emit('orphan', qparts, 'orphan:mod')
        elif nt is ast.ImportFrom:
            if n.module:
                for a in n.names:
                    if n.module == 'subprocess' and a.name in _SUB_VERBS:
                        sub_fns[a.asname or a.name] = a.name
                    if n.module.endswith('urllib.request') and a.name == 'urlopen':
                        urlopen_names.add(a.asname or a.name)
            if res is not None and not guarded and n.module != '__future__':
                if n.level and n.level > 0:
                    drop = n.level - 1
                    base_parts = ['tests'] + (pkg_parts[:len(pkg_parts) - drop] if drop <= len(pkg_parts) else [])
                    base = '.'.join(base_parts + ([n.module] if n.module else []))
                else:
                    base = n.module or ''
                if base and base.split('.')[0] in ('webui', 'scripts', 'tests'):
                    if not res.module_exists(base):
                        emit('orphan', qparts, 'orphan:mod')
                    else:
                        for a in n.names:
                            if a.name != '*' and not res.has_symbol(base, a.name):
                                emit('orphan', qparts, 'orphan:sym')
        elif nt is ast.FunctionDef or nt is ast.AsyncFunctionDef or nt is ast.ClassDef:
            q = '.'.join(qparts + (n.name,))
            is_tested = nt is ast.ClassDef or n.name.startswith('test')
            for dec in n.decorator_list:
                target = dec.func if isinstance(dec, ast.Call) else dec
                tname = target.attr if isinstance(target, ast.Attribute) else (target.id if isinstance(target, ast.Name) else '')
                if not tname.endswith(('skipIf', 'skipUnless')):
                    if tname == 'skip' and is_tested:
                        out['always_skipped'][f'{rel_key}::{q}::skip:dec'] += 1
                    continue
                arg0 = ast.unparse(dec.args[0]) if isinstance(dec, ast.Call) and dec.args else ''
                if stats is not None and ('sys.platform' in arg0 or 'platform.system' in arg0 or 'os.name' in arg0):
                    stats['skip'] += 1
                if is_tested and ((tname.endswith('skipIf') and arg0 == 'True') or (tname.endswith('skipUnless') and arg0 == 'False')):
                    out['always_skipped'][f'{rel_key}::{q}::skip:dec'] += 1
            new_frames, new_sync_fn, new_sync_qual = frames, sync_fn, sync_fn_qual
            if nt is ast.FunctionDef:
                new_sync_fn, new_sync_qual = n, qparts + (n.name,)
                if n.name.startswith('test'):
                    fr = [False]
                    deferred_hollow.append((n, fr, qparts + (n.name,)))
                    new_frames = frames + (fr,)
            nctx = (qparts + (n.name,), guarded, try_body_frames, new_sync_fn, new_sync_qual, new_frames)
            for ch in iter_children(n):
                if type(ch) not in _LEAF:
                    append((ch, nctx))
            continue
        elif nt is ast.Assert:
            if _is_zero_const(n.test, True):
                emit('hollow_assertion', qparts, 'hollow:true')
            if isinstance(n.test, ast.Compare) and len(n.test.ops) == 1 and isinstance(n.test.ops[0], (ast.Eq, ast.Is)) and _same_expr(n.test.left, n.test.comparators[0]):
                emit('hollow_assertion', qparts, 'hollow:self_cmp')
            for fr in frames:
                fr[0] = True
            for tfb in try_body_frames:
                tfb[0] = True
        elif nt is ast.Call:
            fn = n.func
            tf = type(fn)
            if (tf is ast.Attribute and (fn.attr.startswith('assert') or fn.attr in ('fail', 'raises'))) or (tf is ast.Name and fn.id.lstrip('_').startswith('assert')):
                for fr in frames:
                    fr[0] = True
                for tfb in try_body_frames:
                    tfb[0] = True
            nt_kind = _no_timeout_kind(n, aliases)
            if nt_kind:
                emit('no_timeout_calls', qparts, nt_kind)
            if tf is ast.Attribute:
                attr = fn.attr
                if attr == 'skipTest' and sync_fn is not None:
                    rest = _strip_trivia(sync_fn.body)
                    if rest and all((isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and isinstance(st.value.func, ast.Attribute) and (st.value.func.attr == 'skipTest') for st in rest)):
                        out['always_skipped'][f'{rel_key}::{ ".".join(sync_fn_qual) }::skip:call'] = 1
                elif attr in ('assertEqual', 'assertIs') and len(n.args) >= 2 and _same_expr(n.args[0], n.args[1]):
                    emit('hollow_assertion', qparts, 'hollow:self_cmp')
                elif attr == 'assertTrue' and n.args and _is_zero_const(n.args[0], True):
                    emit('hollow_assertion', qparts, 'hollow:true')
        elif nt is ast.For or nt is ast.While:
            if not _strip_trivia(n.body):
                emit('hollow_assertion', qparts, 'hollow:loop')
        elif nt is ast.Try:
            broad = any(hh.type is None or any(x in ast.unparse(hh.type) for x in ('ImportError', 'ModuleNotFoundError', 'Exception')) for hh in n.handlers)
            body_frame = [False]
            deferred_try.append((n, body_frame, qparts))
            nctx_body = (qparts, guarded or broad, try_body_frames + (body_frame,), sync_fn, sync_fn_qual, frames)
            nctx_other = (qparts, guarded or broad, try_body_frames, sync_fn, sync_fn_qual, frames)
            for grp, c in ((n.body, nctx_body), (n.handlers, nctx_other), (n.orelse, nctx_other), (n.finalbody, nctx_other)):
                for ch in grp:
                    if type(ch) not in _LEAF:
                        append((ch, c))
            continue
        elif nt is ast.With:
            if any('assertRaises' in ast.unparse(i.context_expr) for i in n.items) and not guarded:
                ctx = (qparts, True, try_body_frames, sync_fn, sync_fn_qual, frames)
            for ch in iter_children(n):
                if type(ch) not in _LEAF:
                    append((ch, ctx))
            continue
        for ch in iter_children(n):
            if type(ch) not in _LEAF:
                append((ch, ctx))
    for n, fr, qn in deferred_hollow:
        if not fr[0]:
            out['hollow_assertion'][f'{rel_key}::{ ".".join(qn) }::hollow:no_assert'] += 1
    for n, body_frame, qparts in deferred_try:
        if body_frame[0]:
            for hh in n.handlers:
                if _swallow_handler(hh, True):
                    emit('hollow_assertion', qparts, 'hollow:swallow')
    return out
_SHARED_RESOLVER: _Resolver | None = None
_FILE_PART_CACHE: dict[str, tuple[int, int, dict[str, Counter], int]] = {}
def _resolver() -> _Resolver:
    global _SHARED_RESOLVER
    if _SHARED_RESOLVER is None or _SHARED_RESOLVER.root != PROJECT_ROOT:
        _SHARED_RESOLVER = _Resolver(PROJECT_ROOT)
        _FILE_PART_CACHE.clear()
    return _SHARED_RESOLVER
def _scan_one(p: pathlib.Path, resolver: _Resolver) -> tuple[dict[str, Counter], int]:
    rel = p.relative_to(PROJECT_ROOT).as_posix()
    st = p.stat()
    ent = _FILE_PART_CACHE.get(rel)
    if ent is None or ent[0] != st.st_mtime_ns or ent[1] != st.st_size:
        stats = {'skip': 0}
        tree = ast.parse(p.read_text(encoding='utf-8', errors='replace'))
        parts = scan_source(rel, '', resolver, _tree=tree, stats=stats)
        ent = (st.st_mtime_ns, st.st_size, parts, stats['skip'])
        _FILE_PART_CACHE[rel] = ent
    return ent[2], ent[3]
def scan_all() -> dict[str, Counter]:
    """扫描全仓测试文件，返回 ``category -> Counter{指纹键: 次数}``；无副作用（内存缓存按 mtime/size 失效）。"""
    resolver = _resolver()
    merged = {c: Counter() for c in CATEGORIES}
    for p in sorted((PROJECT_ROOT / 'tests').rglob('test*.py')):
        if '__pycache__' in p.parts:
            continue
        parts, _skip = _scan_one(p, resolver)
        for c in CATEGORIES:
            merged[c].update(parts[c])
    return merged
def ratchet_violations(current: dict, baseline: dict) -> dict[str, list[str]]:
    """只降不升棘轮：任何键计数超过基线（或新键基线为 0）都列入违规。"""
    out: dict[str, list[str]] = {}
    for cat in CATEGORIES:
        cur, base, bad = Counter(current.get(cat, {})), dict(baseline.get(cat, {})), []
        for k, cnt in sorted(cur.items()):
            if cnt > int(base.get(k, 0)):
                bad.append(f'{k}: 当前 {cnt} > 基线 {base.get(k, 0)}')
        out[cat] = bad
    return out
def count_platform_skip_decorators() -> int:
    resolver = _resolver()
    total = 0
    for p in (PROJECT_ROOT / 'tests').rglob('test*.py'):
        if '__pycache__' in p.parts:
            continue
        _parts, skip = _scan_one(p, resolver)
        total += skip
    return total
class TestHealthGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first_run = scan_all()
    def test_four_categories_self_samples_in_memory(self):
        src = textwrap.dedent('\n        import unittest, subprocess, requests\n        from webui import defunct_module_053\n        from tests.nonexistent_pkg_053 import missing_fn\n\n        @unittest.skip("never runs")\n        class AlwaysSkipped(unittest.TestCase):\n            def test_never(self):\n                self.assertEqual(1, 1)\n\n        class HollowAndTimeout(unittest.TestCase):\n            def test_empty_loop(self):\n                for i in range(3):\n                    pass\n            def test_swallow(self):\n                try:\n                    self.assertTrue(self.got)\n                except Exception:\n                    pass\n            def test_zero_assert(self):\n                value = compute_value()\n            def test_unbounded(self):\n                subprocess.run(["echo", "x"])\n                worker.join()\n                requests.get("http://127.0.0.1/")\n            def test_controls_not_flagged(self):\n                x = object()\n                self.assertIsInstance(x, object)\n                subprocess.run(["echo", "x"], timeout=5)\n                worker.join(timeout=1)\n                mock.call.wait()\n        ')
        class FakeRes:
            def module_exists(self, m):
                return m != 'tests.nonexistent_pkg_053'
            def has_symbol(self, mod, sym):
                return not (mod == 'webui' and sym == 'defunct_module_053')
        part = scan_source('tests/test_fake_sample.py', src, FakeRes())
        orphan_kinds = {k.split('::')[-1] for k in part['orphan']}
        self.assertEqual(orphan_kinds, {'orphan:mod', 'orphan:sym'})
        self.assertTrue(part['always_skipped'])
        hollow_kinds = {k.split('::')[-1] for k in part['hollow_assertion']}
        for expected in ('hollow:loop', 'hollow:swallow', 'hollow:no_assert'):
            self.assertIn(expected, hollow_kinds)
        nt_kinds = {k.split('::')[-1] for k in part['no_timeout_calls']}
        self.assertEqual(nt_kinds, {'nt:subprocess', 'nt:join', 'nt:network'})
        for k in part['no_timeout_calls']:
            self.assertNotIn('test_controls_not_flagged', k, k)
    def test_self_compare_and_always_true_and_unconditional_skip_call(self):
        src = textwrap.dedent('\n        import unittest\n        class T(unittest.TestCase):\n            @unittest.skipIf(True, "always")\n            def test_a(self):\n                self.assertTrue(True)\n            def test_b(self):\n                x = 1\n                self.assertEqual(x, x)\n            def test_c(self):\n                self.skipTest("always skip at runtime")\n        ')
        part = scan_source('tests/test_sample2.py', src)
        kinds = {k.split('::')[-1] for k in part['hollow_assertion']}
        self.assertIn('hollow:self_cmp', kinds)
        self.assertIn('hollow:true', kinds)
        sk = {k.split('::')[-1] for k in part['always_skipped']}
        self.assertIn('skip:dec', sk)
        self.assertIn('skip:call', sk)
    def test_baselines_decrease_only_ratchet_hard_block(self):
        viols = ratchet_violations(self.first_run, baselines.TEST_HEALTH_BASELINES)
        all_bad = [f'{cat}: {items[:8]}' for cat, items in viols.items() if items]
        self.assertEqual(all_bad, [], '\n'.join(all_bad))
        self.assertEqual(set(baselines.TEST_HEALTH_BASELINES), set(CATEGORIES))
        empty = {c: Counter() for c in CATEGORIES}
        sample_cur = dict(empty)
        sample_cur['orphan'] = Counter({'k1': 2, 'k2': 1})
        base = dict(empty)
        base['orphan'] = {'k1': 1}
        self.assertEqual(len(ratchet_violations(sample_cur, base)['orphan']), 2)
        sample_cur['orphan'] = Counter({'k1': 1})
        self.assertEqual(ratchet_violations(sample_cur, base)['orphan'], [])
    def test_platform_skip_decorator_count_ratchet_and_skip_records(self):
        cnt = count_platform_skip_decorators()
        self.assertLessEqual(cnt, baselines.PLATFORM_SKIP_COUNT)
        self.assertEqual(baselines.PLATFORM_SKIP_COUNT, 4)
        src = (PROJECT_ROOT / 'tests' / 'test_window_controls.py').read_text(encoding='utf-8')
        for field in ('condition', 'reason', 'coverage_gap', 'shipped_on_other_platform'):
            self.assertIn(field, src)
        tree = ast.parse(src)
        skip_records = next((ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.AnnAssign) and getattr(n.target, 'id', '') == 'SKIP_RECORDS'), ())
        self.assertEqual(len(skip_records), 4)
        for rec in skip_records:
            self.assertEqual(set(rec), {'test', 'condition', 'reason', 'coverage_gap', 'shipped_on_other_platform'})
            self.assertTrue(rec['reason'] and rec['coverage_gap'] and not (rec['shipped_on_other_platform'] and not rec['reason']))
        from tests import tiers as _tiers
        for mod, qual, reason in baselines.REAL_TIMEOUT_KEPT_TESTS:
            self.assertEqual(_tiers.tier_of(mod), 'slow', f'{qual} 必须在 slow 层')
            self.assertTrue(reason.strip())
            mpath = PROJECT_ROOT / (mod.replace('.', '/') + '.py')
            cls_name, fn_name = qual[len(mod) + 1:].split('.', 1)
            mtree = ast.parse(mpath.read_text(encoding='utf-8'))
            fns = [f.name for c in mtree.body if isinstance(c, ast.ClassDef) and c.name == cls_name for f in c.body if isinstance(f, ast.FunctionDef)]
            self.assertIn(fn_name, fns, f'保留的真实超时用例被删除: {qual}')
    def test_health_guard_is_static_no_product_imports_and_no_files_left(self):
        tree = ast.parse((PROJECT_ROOT / 'tests' / 'test_test_health.py').read_text(encoding='utf-8'))
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module:
                self.assertFalse(n.module.startswith('webui') or n.module.startswith('scripts'), n.module)
            if isinstance(n, ast.Import):
                for a in n.names:
                    self.assertFalse(a.name.startswith('webui') or a.name.startswith('scripts'), a.name)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                self.assertNotEqual(n.func.id, '__import__')
            if isinstance(n, ast.Attribute):
                self.assertNotEqual(n.attr, 'import_module')
        before = set((p.name for p in PROJECT_ROOT.iterdir()))
        t0 = time.monotonic()
        scan_all()
        elapsed = time.monotonic() - t0
        after = set((p.name for p in PROJECT_ROOT.iterdir()))
        self.assertEqual(before, after, '健康守卫扫描产生了项目根目录残留文件')
        self.assertLess(elapsed, 2.0, f'scan_all 耗时 {elapsed:.3f}s，超过 2 秒上限')
if __name__ == '__main__':
    unittest.main()
