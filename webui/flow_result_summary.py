"""单流程整轮结果状态与完整性汇总规则（049 FR-006）。"""

from __future__ import annotations

from webui.logging_setup import get_logger
from webui.store_flow_results import RESULT_STATUS_VALUES
from webui.whitebox import WhiteboxService

_CONCLUSION_WEIGHT = {
    "failed": 6,
    "unverifiable": 5,
    "interrupted": 4,
    "partial": 3,
    "empty": 2,
    "succeeded": 1,
}
_STATUS_SET = set(RESULT_STATUS_VALUES)


def derive_round_result_status(statuses) -> str:
    """按冻结优先级从各轨 result_status 派生唯一整轮结果状态。"""
    values = [str(value or "").strip() for value in statuses]
    if values and all(value == "done" for value in values):
        return "done"
    if values and all(value == "scraped_only" for value in values):
        return "scraped_only"
    if "partial" in values:
        return "partial"
    if not values or any(value in ("missing", "unknown") or value not in _STATUS_SET for value in values):
        return "unknown"
    return "partial"


def pick_worst_integrity(integrities):
    """挑出 conclusion 权重最大的一条完整完整性快照，并列取第一条。"""
    best = None
    best_weight = 0
    for item in integrities:
        if not isinstance(item, dict):
            continue
        weight = _CONCLUSION_WEIGHT.get(str(item.get("conclusion") or ""), 0)
        if weight > best_weight:
            best = item
            best_weight = weight
    return best


def _track_integrity(service: WhiteboxService, track: dict):
    result_run_id = str(track.get("result_run_id") or "").strip()
    if result_run_id:
        return service.integrity_for_result(
            result_run_id, str(track.get("scrape_run_id") or "").strip(),
        )
    screen_run_id = str(track.get("screen_run_id") or "").strip()
    scrape_run_id = str(track.get("scrape_run_id") or "").strip()
    if screen_run_id:
        return service.report("screening", screen_run_id).get("integrity")
    if scrape_run_id:
        return service.report("scrape", scrape_run_id).get("integrity")
    return None


def summarize_flow_results(store, results) -> dict:
    """汇总整轮 result_status 与跨结果快照/运行报告的完整性最坏结论。"""
    raw_tracks = results.get("tracks") if isinstance(results, dict) else []
    tracks = [track for track in (raw_tracks or []) if isinstance(track, dict)]
    service = WhiteboxService(store)
    logger = get_logger(__name__)
    integrities = []
    for track in tracks:
        try:
            integrities.append(_track_integrity(service, track))
        except Exception as exc:  # noqa: BLE001 - 单轨证据缺失不应拖垮整轮读取
            logger.debug("flow track integrity lookup skipped: %s", type(exc).__name__)
    return {
        "result_status": derive_round_result_status(
            [track.get("result_status") for track in tracks],
        ),
        "integrity": pick_worst_integrity(integrities),
    }
