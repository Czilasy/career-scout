"""未完成轮显式放弃服务（Spec050）。

仅当路由注入的活体任务探针未命中时，才把残留的未完成 Flow 收口为
``stopped``；已完成/已停止轮保持幂等，不删除任何结果或历史。
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import nullcontext
from typing import Callable


class FlowAbandonError(Exception):
    """Structured failure consumed by the HTTP route."""

    def __init__(self, error_code: str, message: str, status_code: int):
        super().__init__(message)
        self.error_code = error_code
        self.message = message
        self.status_code = status_code


class FlowAbandonNotFoundError(FlowAbandonError):
    def __init__(self):
        super().__init__("flow_not_found", "流程不存在或不属于该画像", 404)


class FlowHasActiveTasksError(FlowAbandonError):
    def __init__(self):
        super().__init__(
            "flow_has_active_tasks",
            "本轮仍有任务在运行，请先取消任务后再放弃本轮",
            409,
        )


def abandon_unfinished_flow(
    store,
    flow_id: str,
    profile_id: str,
    *,
    has_active_tasks: Callable[[str], bool],
) -> dict:
    """Abandon one residual unfinished Flow after live-task checks pass."""
    flow_id = str(flow_id or "").strip()
    profile_id = str(profile_id or "").strip()
    if not profile_id:
        raise ValueError("profile_id 不能为空")
    if not flow_id:
        raise ValueError("flow_id 不能为空")

    try:
        flow = store.get_flow(flow_id, profile_id=profile_id)
    except (KeyError, ValueError) as exc:
        raise FlowAbandonNotFoundError() from exc

    if has_active_tasks(flow_id):
        raise FlowHasActiveTasksError()

    if flow.get("legacy"):
        if str(flow.get("status") or "") in {"done", "stopped"}:
            return flow
        raise FlowAbandonNotFoundError()
    if str(flow.get("status") or "") in {"done", "stopped"}:
        return flow

    try:
        return store.abandon_flow(flow_id, profile_id)
    except KeyError as exc:
        raise FlowAbandonNotFoundError() from exc
    except Exception as exc:  # noqa: BLE001 - route maps to structured 500
        raise FlowAbandonError("persistence_failed", "放弃本轮失败", 500) from exc


def has_active_tasks_for_flow(ctx, flow_id: str) -> bool:
    """路由探针：合并检查进程内活动任务与持久化 running/queued 账本。"""
    store = getattr(ctx, "store", None)
    if store is None:
        return False
    try:
        flow = store.get_flow(flow_id)
    except (KeyError, ValueError):
        return False
    if flow.get("legacy"):
        return False
    run_ids = {
        str(track.get(key) or "").strip()
        for track in flow.get("tracks") or []
        for key in ("scrape_run_id", "screen_run_id")
        if str(track.get(key) or "").strip()
    }
    tasks = getattr(ctx, "tasks", {}) or {}
    lock = getattr(ctx, "lock", None)
    terminal = {
        "done", "succeeded", "failed", "stopped", "cancelled",
        "interrupted", "paused", "partial", "error",
    }
    with (lock if lock is not None else nullcontext()):
        items = list(tasks.items()) if isinstance(tasks, Mapping) else []
    for task_id, task in items:
        if not isinstance(task, Mapping):
            continue
        related = (
            str(task_id) in run_ids or str(task.get("flow_id") or "") == str(flow_id)
            or str(task.get("source_task_id") or "") in run_ids
            or str(task.get("task_id") or "") in run_ids
        )
        if not related:
            continue
        status = str(task.get("status") or "").strip().lower()
        stage = str(task.get("stage") or "").strip().lower()
        progress = task.get("progress")
        if not stage and isinstance(progress, Mapping):
            stage = str(progress.get("stage") or "").strip().lower()
        if status in {"running", "queued", "preflight"} or bool(task.get("preflight")):
            return True
        if stage == "preflight" and status not in terminal:
            return True
    for run_id in run_ids:
        for getter in (
            getattr(store, "get_search_run", None),
            getattr(store, "get_screening_run", None),
        ):
            if not callable(getter):
                continue
            try:
                row = getter(run_id)
            except (KeyError, ValueError):
                continue
            if str((row or {}).get("status") or "").strip().lower() in {"running", "queued"}:
                return True
    return False
