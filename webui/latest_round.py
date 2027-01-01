"""最新一轮归属解析服务（Spec050）。

唯一判定源：真实 Flow 与 legacy 结果快照统一按 ``created_at DESC, id DESC``
排序；只有最新头轮可占据 active，其余情况只回退到最近完全完成轮。
归档只提供信息字段 ``archived``，不参与最新判定。
"""

from __future__ import annotations

from typing import Any

from webui.platform_specs import platform_keys


def _normalize_platform(value: Any) -> str:
    """平台键归一：空值回退 BOSS（旧数据），未知平台显式报错不回退。"""
    text = str(value or "").strip().lower()
    if not text:
        return "boss"
    if text not in set(platform_keys()):
        raise ValueError(f"未知平台键: {text}")
    return text


def _track_summary(track: dict[str, Any]) -> dict[str, Any]:
    return {
        "platform": _normalize_platform(track.get("platform")),
        "status": str(track.get("status") or ""),
        "stage": track.get("stage") or None,
        "result_run_id": str(track.get("result_run_id") or "") or None,
    }


def _collect_tracks(flow: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, str]]:
    summaries: list[dict[str, Any]] = []
    run_ids: dict[str, str] = {}
    for track in flow.get("tracks") or []:
        if not isinstance(track, dict):
            continue
        summary = _track_summary(track)
        summaries.append(summary)
        run_id = summary["result_run_id"]
        if run_id:
            run_ids.setdefault(summary["platform"], run_id)
    return summaries, run_ids


def _snapshot_exists(store, run_id: str) -> bool:
    if not run_id:
        return False
    getter = getattr(store, "get_screening_run", None)
    if not callable(getter):
        return False
    try:
        row = getter(str(run_id))
    except Exception:  # noqa: BLE001 - projection must stay readable
        return False
    return bool(row) and str((row or {}).get("record_kind") or "") == "result_snapshot"


def _all_archived(store, run_ids: dict[str, str]) -> bool:
    if not run_ids:
        return False
    getter = getattr(store, "get_screening_run", None)
    if not callable(getter):
        return False
    for run_id in run_ids.values():
        try:
            row = getter(str(run_id))
        except Exception:  # noqa: BLE001 - missing snapshot cannot prove archived
            return False
        if not row or row.get("archived_at") is None:
            return False
    return True


def _empty_descriptor() -> dict[str, Any]:
    return {
        "state": "empty",
        "flow_id": None,
        "selection": None,
        "mode": None,
        "legacy": False,
        "status": None,
        "archived": None,
        "result_run_ids": {},
        "tracks": [],
    }


def _descriptor(store, flow: dict[str, Any], state: str) -> dict[str, Any]:
    tracks, run_ids = _collect_tracks(flow)
    selection = flow.get("selection")
    if selection not in {"all", *platform_keys()}:
        selection = None
    return {
        "state": state,
        "flow_id": str(flow.get("id") or "") or None,
        "selection": selection,
        "mode": selection,
        "legacy": bool(flow.get("legacy")),
        "status": flow.get("status"),
        "archived": _all_archived(store, run_ids) if state == "completed" else None,
        "result_run_ids": run_ids,
        "tracks": tracks,
    }


def _visible_flows(store, profile_id: str) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    flows = store.list_flows(profile_id, include_legacy=True)
    history_rows = store.list_history_rounds(profile_id=profile_id)
    history_by_id = {
        str(row.get("id") or ""): row
        for row in history_rows
        if str(row.get("profile_id") or "") == str(profile_id)
    }
    real_result_ids = {
        str(track.get("result_run_id"))
        for flow in flows
        if not flow.get("legacy")
        for track in flow.get("tracks", [])
        if track.get("result_run_id")
    }
    visible: list[dict[str, Any]] = []
    for flow in flows:
        if flow.get("legacy"):
            flow_id = str(flow.get("id") or "")
            if flow_id in real_result_ids:
                continue
            if flow_id not in history_by_id:
                continue
            if str(flow.get("profile_id") or "") != str(profile_id):
                continue
        visible.append(flow)
    return visible, history_by_id


def _real_flow_completed(store, flow: dict[str, Any]) -> bool:
    if str(flow.get("status") or "") != "done":
        return False
    for track in flow.get("tracks") or []:
        result_run_id = str(track.get("result_run_id") or "").strip()
        if result_run_id and _snapshot_exists(store, result_run_id):
            return True
    return False


def resolve_latest_round(store, profile_id: str) -> dict[str, Any]:
    """Return the LatestRoundDescriptor for one profile."""
    profile_id = str(profile_id or "").strip()
    if not profile_id:
        raise ValueError("profile_id 不能为空")
    visible, _history = _visible_flows(store, profile_id)
    if not visible:
        return _empty_descriptor()

    head = visible[0]
    if not head.get("legacy") and str(head.get("status") or "") not in {"done", "stopped"}:
        return _descriptor(store, head, "active")

    for flow in visible:
        if flow.get("legacy"):
            return _descriptor(store, flow, "completed")
        if _real_flow_completed(store, flow):
            return _descriptor(store, flow, "completed")
    return _empty_descriptor()


def resolve_latest_real_flow(store, profile_id: str) -> dict[str, Any] | None:
    """Return the real Flow at the latest position, or None for legacy/empty."""
    descriptor = resolve_latest_round(store, profile_id)
    if descriptor["state"] == "empty" or descriptor.get("legacy"):
        return None
    flow_id = str(descriptor.get("flow_id") or "")
    if not flow_id:
        return None
    try:
        return store.get_flow(flow_id, profile_id=profile_id)
    except (KeyError, ValueError):
        return None


def latest_run_ids(descriptor: dict[str, Any]) -> set[str]:
    """Return result snapshot ids that are allowed to carry ``is_latest``."""
    if descriptor.get("state") != "completed":
        return set()
    return {
        str(run_id)
        for run_id in (descriptor.get("result_run_ids") or {}).values()
        if run_id
    }
