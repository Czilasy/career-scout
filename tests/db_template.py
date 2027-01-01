"""测试模板库与真实睡眠探测（Spec 053 T020/T021/T022/T026，仅测试侧使用）。

进程内首次需要模板库时，以 ``CAREER_SCOUT_ENV=test`` 完整跑一遍 ``TaskStore`` 建库与
全部迁移，做 WAL checkpoint 并确认无 ``-wal``/``-shm`` 残留，此后复制模板文件给新库。
排除名单内的迁移/回填测试与已存在目标文件的构造直接走原始 ``TaskStore.__init__``。
"""

from __future__ import annotations

import atexit
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import time

# 依赖迁移过程本身或旧库初始状态、显式排除在模板复用之外的模块（去 tests. 前缀）。
EXCLUDED_MODULES = frozenset({
    "test_migration_backup",
    "test_indexes",
    "webui_store.test_store_migrations",
})

_TEMPLATE_DIR: str | None = None
_TEMPLATE_DB: str | None = None
_ORIG_INIT = None
_HOOK_INSTALLED = False
_LOCK = threading.RLock()
_COPY_LOCK = threading.RLock()
_TEMPLATE_ENABLED = True

_ORIG_SLEEP = time.sleep
_SLEEP_INSTALLED = False
_SLEEP_RECORDS: list[tuple[float, str]] = []
_SLEEP_THRESHOLD = 0.05

def _norm_module(name: str) -> str:
    return str(name or "").removeprefix("tests.")

def template_enabled() -> bool:
    return _TEMPLATE_ENABLED and os.environ.get("CAREER_SCOUT_TEST_DB_TEMPLATE", "1") != "0"

def set_template_enabled(enabled: bool) -> None:
    global _TEMPLATE_ENABLED
    _TEMPLATE_ENABLED = bool(enabled)

def template_db_path() -> str | None:
    return _TEMPLATE_DB

def _cleanup_template_dir() -> None:
    if not _TEMPLATE_DIR:
        return
    for root, _dirs, files in os.walk(_TEMPLATE_DIR):
        for fname in files:
            try:
                os.chmod(os.path.join(root, fname), 0o666)
            except OSError:
                pass
    shutil.rmtree(_TEMPLATE_DIR, ignore_errors=True)

def ensure_template() -> str:
    """建一次进程内只读模板库并返回其路径（幂等、线程安全）。"""
    global _TEMPLATE_DIR, _TEMPLATE_DB
    with _LOCK:
        if _TEMPLATE_DB and os.path.isfile(_TEMPLATE_DB):
            return _TEMPLATE_DB
        from webui.store import TaskStore

        tpl_dir = tempfile.mkdtemp(prefix="career_scout_db_template_")
        tpl_db = os.path.join(tpl_dir, "template.db")
        old_env = os.environ.get("CAREER_SCOUT_ENV")
        os.environ["CAREER_SCOUT_ENV"] = "test"
        try:
            init_fn = _ORIG_INIT or TaskStore.__init__
            init_fn(TaskStore.__new__(TaskStore), tpl_db)
        finally:
            if old_env is None:
                os.environ.pop("CAREER_SCOUT_ENV", None)
            else:
                os.environ["CAREER_SCOUT_ENV"] = old_env
        conn = sqlite3.connect(tpl_db, timeout=10)
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.commit()
        finally:
            conn.close()
        if os.path.exists(tpl_db + "-wal") or os.path.exists(tpl_db + "-shm"):
            raise RuntimeError("模板库 WAL 未清空，存在 -wal/-shm 残留")
        os.chmod(tpl_db, 0o444)
        _TEMPLATE_DIR = tpl_dir
        _TEMPLATE_DB = tpl_db
        atexit.register(_cleanup_template_dir)
        return tpl_db

def copy_template_to(dst_path: str | os.PathLike[str]) -> None:
    """原子复制模板到目标路径并恢复可写权限（临时文件设权限后 os.replace，防并发覆盖）。"""
    dst = os.path.abspath(os.fspath(dst_path))
    ddir = os.path.dirname(dst) or "."
    os.makedirs(ddir, exist_ok=True)
    tmp = dst + ".tpltmp"
    with _COPY_LOCK:
        for suffix in ("-wal", "-shm", ".tpltmp"):
            sidecar = (dst + suffix) if suffix != ".tpltmp" else tmp
            if os.path.exists(sidecar):
                os.unlink(sidecar)
        shutil.copyfile(ensure_template(), tmp)
        os.chmod(tmp, 0o666)
        os.replace(tmp, dst)

def _caller_excluded() -> bool:
    frame = sys._getframe(1)
    for _ in range(60):
        if frame is None: break
        mod = frame.f_globals.get("__name__", "")
        if _norm_module(mod) in EXCLUDED_MODULES:
            return True
        inst = frame.f_locals.get("self")
        if inst is not None and hasattr(inst, "_testMethodName"):
            if _norm_module(getattr(type(inst), "__module__", "")) in EXCLUDED_MODULES:
                return True
        frame = frame.f_back
    return False

def install_task_store_template_hook() -> None:
    """包装 ``TaskStore.__init__``：目标不存在且未排除时先复制模板再走原逻辑。"""
    global _HOOK_INSTALLED, _ORIG_INIT
    if _HOOK_INSTALLED:
        return
    from webui.store import TaskStore

    _ORIG_INIT = TaskStore.__init__

    def _wrapped_init(self, db_path, *args, **kwargs):
        raw = os.fspath(db_path)
        target = os.path.abspath(raw)
        with _COPY_LOCK:
            use_tpl = (raw != ":memory:" and template_enabled()
                       and not os.path.exists(target) and not _caller_excluded())
            if use_tpl:
                copy_template_to(target)
        _ORIG_INIT(self, db_path, *args, **kwargs)

    TaskStore.__init__ = _wrapped_init
    _HOOK_INSTALLED = True

def _recording_sleep(secs):
    try:
        val = float(secs)
    except (TypeError, ValueError):
        val = 0.0
    if val >= _SLEEP_THRESHOLD and len(_SLEEP_RECORDS) < 20000:
        caller = sys._getframe(1)
        loc = f"{caller.f_code.co_filename}:{caller.f_lineno}:{caller.f_code.co_name}"
        _SLEEP_RECORDS.append((val, loc))
    _ORIG_SLEEP(secs)

def install_real_sleep_probe() -> None:
    """安装真实睡眠记录（不缩短睡眠本身，只记录 >=0.05 秒调用供快层收尾判红）。"""
    global _SLEEP_INSTALLED
    if not _SLEEP_INSTALLED:
        time.sleep = _recording_sleep
        _SLEEP_INSTALLED = True

def reset_sleep_records() -> None:
    _SLEEP_RECORDS.clear()

def sleep_records() -> list[tuple[float, str]]:
    return list(_SLEEP_RECORDS)

def assert_no_fast_sleeps() -> None:
    """快层结束后调用：若有 >=0.05 秒真实睡眠记录则抛 AssertionError。"""
    records = sleep_records()
    if records:
        preview = "\n".join(f"  {secs:.3f}s at {loc}" for secs, loc in records[:20])
        raise AssertionError(
            f"快层出现 {len(records)} 次 >=0.05 秒真实睡眠（须移到 mid/slow 或改事件驱动）：\n{preview}"
        )
