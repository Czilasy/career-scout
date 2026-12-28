"""结果 CSV 导出分组与行序列化纯规则（049 FR-001）。"""

from __future__ import annotations

import csv
import io

COLUMNS = (
    "title", "company", "salary", "location", "experience", "degree",
    "verdict", "reason", "job_link",
)


def _clean_jobs(payloads, key: str) -> list[dict]:
    rows = []
    for payload in payloads:
        result = payload.get("result") or {}
        values = result.get(key)
        if isinstance(values, list):
            rows.extend(item for item in values if isinstance(item, dict))
    return rows


def _link(job: dict) -> str:
    return str(job.get("canonical_url") or job.get("source_url") or "")


def _write_row(writer, values: dict, safe_cell) -> None:
    writer.writerow({key: safe_cell(values.get(key, "")) for key in COLUMNS})


def _write_section(writer, label: str, rows: list[dict], safe_cell) -> None:
    section = {key: "" for key in COLUMNS}
    section["title"] = label
    _write_row(writer, section, safe_cell)
    for row in rows:
        _write_row(writer, row, safe_cell)


def _scraped_job_row(job: dict) -> dict:
    # 010 契约：未筛选轮第一段 jobs 行的 reason 原行为保持空串。
    return {**job, "verdict": job.get("verdict") or "", "reason": "", "job_link": _link(job)}


def _dropped_row(job: dict, *, fallback_verdict_reason: bool) -> dict:
    reason = job.get("reason") or (job.get("verdict_reason") if fallback_verdict_reason else "") or ""
    return {**job, "verdict": "dropped", "reason": reason, "job_link": _link(job)}


def build_export_csv(payloads, *, all_scraped_only: bool, safe_cell) -> str:
    """生成不带 BOM 的 CSV；全未筛选走两段，其余按真实判定走四段。"""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, extrasaction="ignore")
    writer.writeheader()
    if all_scraped_only:
        _write_section(writer, "匹配：", [_scraped_job_row(j) for j in _clean_jobs(payloads, "jobs")], safe_cell)
        _write_section(writer, "不匹配：", [_dropped_row(j, fallback_verdict_reason=False) for j in _clean_jobs(payloads, "dropped")], safe_cell)
        return buffer.getvalue()

    sections: dict[str, list[dict]] = {"匹配：": [], "不匹配：": [], "待确认：": []}
    for job in _clean_jobs(payloads, "jobs"):
        raw = job.get("verdict")
        verdict = "not_match" if raw == "mismatch" else raw
        link = _link(job)
        if verdict == "match":
            reason = job.get("verdict_reason") or job.get("reason") or ""
            sections["匹配："].append({**job, "verdict": "match", "reason": reason, "job_link": link})
        elif verdict == "not_match":
            sections["不匹配："].append({
                **job, "verdict": "not_match",
                "reason": job.get("verdict_reason") or "", "job_link": link,
            })
        else:
            shown_verdict = "uncertain" if raw in (None, "", "uncertain") else str(raw)
            sections["待确认："].append({
                **job, "verdict": shown_verdict,
                "reason": job.get("verdict_reason") or "", "job_link": link,
            })
    for label in ("匹配：", "不匹配：", "待确认："):
        _write_section(writer, label, sections[label], safe_cell)
    dropped = [_dropped_row(j, fallback_verdict_reason=True) for j in _clean_jobs(payloads, "dropped")]
    _write_section(writer, "已筛除：", dropped, safe_cell)
    return buffer.getvalue()
