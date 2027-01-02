# -*- coding: utf-8 -*-
"""猎聘 CDP Source 适配器（054 私有树枝）。

实现 ``JobSource`` 契约：登录态预检、页内列表请求、分页截断与后台详情读取。
详情通过独立后台标签直接以详情 URL 新建读取，读完关闭；不伪造 JD。
"""

from __future__ import annotations

import threading

from webui.logging_setup import get_logger
from webui.platforms import get_platform
from webui.platforms_filters import validate_filter_values
from webui.liepin import filters as lp_filters
from webui.liepin.detail_parser import (
    classify_detail_payload,
    merge_detail_into_job,
    parse_detail_payload,
)
from webui.liepin.input_adapter import validate_liepin_plan_item
from webui.source_breaker import SourceCircuitBreaker, SourceOutcome
from scripts.liepin.urls import normalize_liepin_job_url

logger = get_logger(__name__)

from webui.liepin.source_support import (
    DEFAULT_PAGE_INTERVAL_SECONDS,
    _DETAIL_SIGNAL_MAP,
    _LIST_SIGNAL_MAP,
    _PREFLIGHT_SIGNAL_MAP,
    default_coarse_filter_provider as _default_coarse_filter_provider,
    failed_reason as _failed_reason,
    persist_login_state,
    safe_log as _safe_log,
)


class LiepinCdpSource:
    """猎聘 in-process CDP source。"""

    platform: str = "liepin"

    def __init__(
        self,
        *,
        cdp_port: int | None = None,
        browser_account: str | None = None,
        profile_key: str | None = None,
        run_id: str = "",
        cancel_event=None,
        breaker: SourceCircuitBreaker | None = None,
        coarse_filter_provider=None,
        preflight_runner=None,
        list_runner=None,
        detail_runner=None,
        sleeper=None,
        min_page_interval: float = DEFAULT_PAGE_INTERVAL_SECONDS,
    ):
        if cdp_port is None:
            cdp_port = get_platform("liepin").default_cdp_port
        if not isinstance(cdp_port, int) or isinstance(cdp_port, bool) or cdp_port <= 0:
            raise ValueError("cdp_port 必须为正整数")
        account = str(browser_account or "").strip()
        expected_profile_key = f"liepin:{account}" if account else ""
        if profile_key is not None and profile_key != expected_profile_key:
            raise ValueError("profile_key 必须为 'liepin:<browser_account>'")
        self.browser_account = account
        self.cdp_port = int(cdp_port)
        self.profile_key = expected_profile_key
        self.run_id = str(run_id or "").strip()
        self.breaker = breaker or SourceCircuitBreaker()
        self.cancel_event = cancel_event or threading.Event()
        self._coarse_filter_provider = coarse_filter_provider
        self._sleeper = sleeper or self._default_sleeper
        self.min_page_interval = max(0.0, float(min_page_interval))
        self._preflight_runner = preflight_runner or self._load_preflight_runner()
        self._list_runner = list_runner or self._load_list_runner()
        self._detail_runner = detail_runner or self._load_detail_runner()
        # 同一 Source 实例内记住最近响应返回的 totalPage，浏览器失联重试时
        # 作为已知总页数传给分页 runner，避免把越界页作为首个请求发出去。
        self._known_total_pages: dict[str, int] = {}

    @staticmethod
    def _load_preflight_runner():
        from scripts.liepin.search import preflight

        return preflight

    def _load_list_runner(self):
        from scripts.liepin.search import build_plan_runner

        return build_plan_runner(
            cancel_check=self._is_cancelled,
            sleeper=self._sleeper,
            min_page_interval=self.min_page_interval,
        )

    def _load_detail_runner(self):
        from scripts.liepin.detail import build_detail_runner

        return build_detail_runner(
            sleeper=self._sleeper, cancel_check=self._is_cancelled,
        )

    def _default_sleeper(self, seconds: float, cancel_check=None) -> None:
        import time

        deadline = time.time() + max(0.0, float(seconds))
        while time.time() < deadline:
            if self.cancel_event.is_set() or (cancel_check is not None and cancel_check()):
                return
            time.sleep(min(0.2, max(0.0, deadline - time.time())))

    def cancel(self) -> None:
        self.cancel_event.set()

    def close(self) -> None:
        self.cancel()

    def _is_cancelled(self) -> bool:
        return bool(self.cancel_event.is_set())

    # ------------------------------------------------------------------
    # preflight
    # ------------------------------------------------------------------

    def preflight(self) -> SourceOutcome:
        return self._outcome_for_preflight(self._fresh_preflight_signal())

    def recheck_login(self) -> SourceOutcome:
        return self._outcome_for_preflight(self._fresh_preflight_signal())

    def preflight_after_profile_switch(self) -> SourceOutcome:
        return self.recheck_login()

    def _fresh_preflight_signal(self) -> str:
        if self.breaker.is_open():
            if not self.breaker.cooldown_elapsed():
                return "breaker_open"
            if not self.breaker.try_reset(True):
                return "breaker_open"
        try:
            signal = self._preflight_runner(
                self.cdp_port, sleeper=self._sleeper, cancel_check=self._is_cancelled,
            )
        except TypeError:
            signal = self._preflight_runner(self.cdp_port)
        except Exception:
            logger.debug("猎聘预检调用异常", exc_info=True)
            signal = "cdp_unreachable"
        return str(signal or "cdp_unreachable")

    def _outcome_for_preflight(self, signal: str) -> SourceOutcome:
        persist_login_state(self.browser_account, signal)
        if signal == "breaker_open":
            code = self.breaker.open_failure_code()
            return SourceOutcome.failure(
                failed_code=code,
                safe_log=_safe_log(stage="preflight", failed_code=code),
                failed_reason=_failed_reason(code),
            )
        failed_code = _PREFLIGHT_SIGNAL_MAP.get(signal, "source_unknown_error")
        if failed_code is None:
            self.breaker.record_success()
            return SourceOutcome.success(
                safe_log=_safe_log(
                    stage="preflight", counts={"cdp_port": self.cdp_port, "ready": 1},
                ),
            )
        if failed_code in SourceCircuitBreaker.SIGNAL_CODES:
            self.breaker.record_signal(failed_code)
        return SourceOutcome.failure(
            failed_code=failed_code,
            safe_log=_safe_log(
                stage="preflight", failed_code=failed_code,
                counts={"cdp_port": self.cdp_port},
            ),
            failed_reason=_failed_reason(failed_code),
        )

    # ------------------------------------------------------------------
    # list
    # ------------------------------------------------------------------

    def _remote_params(self) -> dict[str, str]:
        values: dict = {}
        if self._coarse_filter_provider is not None:
            try:
                values = self._coarse_filter_provider(self.run_id) or {}
            except Exception:
                logger.exception("猎聘粗筛参数读取失败（按无筛选继续）")
                values = {}
        extra: dict = {}
        for key, raw in (values or {}).items() if isinstance(values, dict) else ():
            if key not in lp_filters.LIEPIN_FILTER_FIELDS:
                continue
            if key == "recruiter_activity":
                continue
            extra[key] = raw
        if not extra:
            return {}
        try:
            clean = validate_filter_values(
                "liepin",
                schema_version=get_platform("liepin").filter_schema.schema_version,
                screening_fields=extra,
            )
        except ValueError:
            logger.debug("猎聘筛选值校验失败，逐字段过滤", exc_info=True)
            clean = self._sanitize_filter_values(extra)
        return lp_filters.to_remote_params(clean)

    @staticmethod
    def _sanitize_filter_values(values: dict) -> dict[str, list[str]]:
        schema = get_platform("liepin").filter_schema
        clean: dict[str, list[str]] = {}
        for key, raw in values.items():
            field = schema.get_field(key)
            if field is None:
                continue
            raw_items = raw if isinstance(raw, (list, tuple)) else [raw]
            valid_values = set(field.option_values())
            accepted = [
                str(item).strip() for item in raw_items
                if str(item).strip() in valid_values
            ]
            if not field.multiple:
                accepted = accepted[:1]
            if accepted:
                clean[key] = accepted
        return clean

    def fetch_list(self, plan_item: dict, *, on_page_completed=None) -> SourceOutcome:
        ok, reason = validate_liepin_plan_item(plan_item)
        if not ok:
            failed_code = (
                "source_input_drift" if reason == "input_hash_mismatch"
                else "source_invalid_output"
            )
            return SourceOutcome.failure(
                failed_code=failed_code,
                safe_log=_safe_log(
                    stage="list", failed_code=failed_code,
                    counts={"reason": reason[:32]},
                ),
                failed_reason=(
                    _failed_reason(failed_code)
                    if failed_code == "source_input_drift"
                    else f"猎聘计划输入校验失败: {reason}"
                ),
            )
        page_evidence: list[dict] = []

        def _page_event(event):
            if isinstance(event, dict):
                page_evidence.append(dict(event))
            if on_page_completed is not None:
                on_page_completed(event)

        runner_plan = dict(plan_item)
        combo_key = str(plan_item.get("combo_key") or "")
        known_total = self._known_total_pages.get(combo_key)
        if known_total is not None:
            runner_plan["known_total_pages"] = known_total
        runner_plan["cdp_port"] = self.cdp_port
        runner_plan["remote_params"] = self._remote_params()
        runner_plan["on_page_completed"] = _page_event
        runner_plan.setdefault("page_interval", self.min_page_interval)
        try:
            result = self._list_runner(runner_plan)
        except Exception:
            logger.exception("猎聘列表 runner 异常（已脱敏）")
            return SourceOutcome.failure(
                failed_code="source_unknown_error",
                safe_log=_safe_log(stage="list", failed_code="source_unknown_error"),
                failed_reason=_failed_reason("source_unknown_error"),
            )
        if isinstance(result, tuple) and len(result) == 2:
            signal, jobs = result
            quality: dict = {}
        elif isinstance(result, dict):
            signal = result.get("signal")
            jobs = result.get("jobs") or []
            quality = result.get("quality_counts") or {}
            if not page_evidence:
                page_evidence.extend(result.get("page_evidence") or [])
        else:
            signal, jobs, quality = "invalid_output", [], {}
        signal = str(signal or "invalid_output")
        last = page_evidence[-1] if page_evidence else {}
        scope_complete = last.get("scope_complete")
        source_exhausted = last.get("source_exhausted")
        stop_reason = last.get("stop_reason")
        total_count = last.get("total_count")
        platform_cap = bool(last.get("platform_cap"))
        last_total_page = last.get("total_page")
        if not page_evidence and isinstance(result, dict):
            scope_complete = result.get("scope_complete")
            source_exhausted = result.get("source_exhausted")
            stop_reason = result.get("stop_reason")
            total_count = result.get("total_count")
            platform_cap = bool(result.get("platform_cap"))
            last_total_page = result.get("total_page")
        if (
            combo_key
            and isinstance(last_total_page, int)
            and not isinstance(last_total_page, bool)
            and last_total_page >= 0
        ):
            self._known_total_pages[combo_key] = last_total_page
        quality = dict(quality or {})
        if platform_cap:
            quality["platform_cap"] = True
        if signal == "ok":
            if jobs:
                self.breaker.record_success()
                return SourceOutcome.success(
                    jobs=list(jobs),
                    safe_log=_safe_log(
                        stage="list",
                        counts={
                            "job_count": len(jobs),
                            "cdp_port": self.cdp_port,
                            "platform_cap": 1 if platform_cap else 0,
                        },
                    ),
                    input_hash=str(plan_item.get("input_hash") or ""),
                    scope_complete=scope_complete,
                    source_exhausted=source_exhausted,
                    stop_reason=stop_reason,
                    page_evidence=page_evidence,
                    quality_counts=quality,
                )
            kind = "filtered_to_empty" if int(quality.get("page_raw") or 0) > 0 else "api_pos_items_empty"
            return SourceOutcome.reported_empty(
                empty_evidence={
                    "kind": kind,
                    "fixture_version": "liepin-list-v1",
                    "marker": "liepin_job_items_empty",
                    "stop_reason": stop_reason,
                    "total_count": total_count,
                    "platform_cap": platform_cap,
                },
                safe_log=_safe_log(stage="list", counts={"empty_result": 1}),
                input_hash=str(plan_item.get("input_hash") or ""),
                scope_complete=scope_complete,
                source_exhausted=source_exhausted,
                stop_reason=stop_reason,
                page_evidence=page_evidence,
            )
        failed_code = _LIST_SIGNAL_MAP.get(signal, "source_unknown_error") or "source_unknown_error"
        if failed_code in SourceCircuitBreaker.SIGNAL_CODES:
            self.breaker.record_signal(failed_code)
        return SourceOutcome.failure(
            failed_code=failed_code,
            safe_log=_safe_log(stage="list", failed_code=failed_code),
            failed_reason=_failed_reason(failed_code),
        )

    # ------------------------------------------------------------------
    # detail
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_detail_input(job: object) -> tuple[bool, str]:
        if not isinstance(job, dict):
            return False, "job_not_dict"
        if str(job.get("platform") or "") != "liepin":
            return False, "platform_mismatch"
        if not str(job.get("platform_job_id") or job.get("job_id") or "").strip():
            return False, "missing_platform_job_id"
        raw_url = str(job.get("canonical_url") or job.get("source_url") or "").strip()
        if not raw_url:
            return False, "missing_canonical_url"
        if not normalize_liepin_job_url(raw_url):
            return False, "platform_url_mismatch"
        return True, "ok"

    @staticmethod
    def _detail_from_payload(job: dict, payload: dict) -> dict:
        parsed = parse_detail_payload(payload)
        merged = merge_detail_into_job(job, parsed)
        canonical = normalize_liepin_job_url(
            str(job.get("canonical_url") or job.get("source_url") or "")
        )
        if canonical:
            merged["canonical_url"] = canonical
            merged["source_url"] = canonical
        return merged

    def _detail_signal_from_runner(self, job: dict) -> tuple[str, dict]:
        try:
            result = self._detail_runner(job, cdp_port=self.cdp_port)
        except TypeError:
            result = self._detail_runner(job)
        except Exception:
            logger.exception("猎聘详情 runner 异常（已脱敏）")
            return "cdp_unreachable", {}
        if isinstance(result, tuple) and len(result) == 2:
            signal, payload = result
        elif isinstance(result, dict):
            signal = result.get("signal")
            payload = result.get("payload") or {}
        else:
            signal, payload = "invalid_output", {}
        signal = str(signal or "invalid_output")
        if signal == "ok" and isinstance(payload, dict):
            payload_signal = classify_detail_payload(payload)
            if payload_signal != "ok":
                signal = payload_signal
        return signal, payload if isinstance(payload, dict) else {}

    def _detail_failure(self, signal: str, *, stage: str) -> SourceOutcome:
        failed_code = _DETAIL_SIGNAL_MAP.get(signal, "source_unknown_error") or "source_unknown_error"
        if failed_code in SourceCircuitBreaker.SIGNAL_CODES:
            self.breaker.record_signal(failed_code)
        return SourceOutcome.failure(
            failed_code=failed_code,
            safe_log=_safe_log(stage=stage, failed_code=failed_code),
            failed_reason=_failed_reason(failed_code),
        )

    def fetch_detail(self, job: dict, *, detail_output_path: str | None = None) -> SourceOutcome:
        del detail_output_path
        ok, reason = self._validate_detail_input(job)
        if not ok:
            return SourceOutcome.failure(
                failed_code="source_invalid_output",
                safe_log=_safe_log(
                    stage="detail", failed_code="source_invalid_output",
                    counts={"reason": reason[:32]},
                ),
                failed_reason=f"详情输入校验失败: {reason}",
            )
        signal, payload = self._detail_signal_from_runner(job)
        if signal != "ok":
            return self._detail_failure(signal, stage="detail")
        try:
            detail = self._detail_from_payload(job, payload)
        except ValueError as exc:
            return SourceOutcome.failure(
                failed_code="source_invalid_output",
                safe_log=_safe_log(
                    stage="detail", failed_code="source_invalid_output",
                    counts={"reason": str(exc)[:32]},
                ),
                failed_reason=f"猎聘详情解析失败: {exc}",
            )
        return SourceOutcome.success(
            detail=detail,
            safe_log=_safe_log(
                stage="detail",
                counts={
                    "has_detail": 1 if detail.get("jd") else 0,
                    "detail_missing": 1 if not detail.get("jd") else 0,
                },
            ),
        )

    def fetch_details_batch(
        self, jobs: list[dict], *, detail_output_path: str | None = None,
        event_callback=None, on_item_done=None, **bounded_options,
    ) -> dict[str, SourceOutcome]:
        del detail_output_path, event_callback, bounded_options
        results: dict[str, SourceOutcome] = {}
        completed = 0
        for index, job in enumerate(jobs):
            if on_item_done is not None:
                completed = min(completed + 1, len(jobs))
                try:
                    on_item_done(completed)
                except Exception:
                    logger.debug("猎聘批量进度回调失败（不阻断）", exc_info=True)
            if self._is_cancelled():
                results[f"idx{index}"] = SourceOutcome.failure(
                    failed_code="source_status_unclear",
                    safe_log=_safe_log(
                        stage="batch", failed_code="source_status_unclear",
                        counts={"cancelled": 1},
                    ),
                    failed_reason="任务已取消，详情未读取",
                )
                continue
            if not isinstance(job, dict):
                results[f"idx{index}"] = SourceOutcome.failure(
                    failed_code="source_invalid_output",
                    safe_log=_safe_log(
                        stage="batch", failed_code="source_invalid_output",
                        counts={"idx": index, "reason": "not_dict"},
                    ),
                    failed_reason="详情输入必须是对象",
                )
                continue
            ok, reason = self._validate_detail_input(job)
            key = str(job.get("platform_job_id") or job.get("job_id") or "").strip() or f"idx{index}"
            if not ok:
                results[key] = SourceOutcome.failure(
                    failed_code="source_invalid_output",
                    safe_log=_safe_log(
                        stage="batch", failed_code="source_invalid_output",
                        counts={"idx": index, "reason": reason[:24]},
                    ),
                    failed_reason=f"详情输入校验失败: {reason}",
                )
                continue
            signal, payload = self._detail_signal_from_runner(job)
            if signal != "ok":
                results[key] = self._detail_failure(signal, stage="batch")
                continue
            try:
                detail = self._detail_from_payload(job, payload)
            except ValueError as exc:
                results[key] = SourceOutcome.failure(
                    failed_code="source_invalid_output",
                    safe_log=_safe_log(
                        stage="batch", failed_code="source_invalid_output",
                        counts={"idx": index, "reason": str(exc)[:24]},
                    ),
                    failed_reason=f"猎聘详情解析失败: {exc}",
                )
                continue
            results[key] = SourceOutcome.success(
                detail=detail,
                safe_log=_safe_log(
                    stage="batch",
                    counts={"idx": index, "has_detail": 1 if detail.get("jd") else 0},
                ),
            )
        return results


#: 树干统一装配上下文（平台无关）；本树枝构造器不接收，工厂收到后丢弃。
_TRUNK_ASSEMBLY_KEYS = frozenset({
    "source_class", "artifact_root", "python_executable", "in_process", "default_port",
})


def make_liepin_cdp_source(
    store=None, *, run_id: str = "", browser_account: str = "",
    cdp_port: int | None = None, profile_key: str | None = None,
    breaker: SourceCircuitBreaker | None = None, cancel_event=None,
    coarse_filter_provider=None, **kwargs,
) -> LiepinCdpSource:
    """工厂：注入默认粗筛读取，其余依赖可覆盖（测试 mock）。"""
    provider = coarse_filter_provider
    if provider is None:
        provider = _default_coarse_filter_provider(store, run_id)
    for key in _TRUNK_ASSEMBLY_KEYS:
        kwargs.pop(key, None)
    return LiepinCdpSource(
        cdp_port=cdp_port,
        browser_account=browser_account,
        profile_key=profile_key,
        run_id=run_id,
        breaker=breaker,
        cancel_event=cancel_event,
        coarse_filter_provider=provider,
        **kwargs,
    )


def clone_liepin_source(source: LiepinCdpSource, *args, **kwargs) -> LiepinCdpSource:
    """账号轮询克隆：共享 provider、生成独立 breaker，避免跨账号串熔断。"""
    new_kwargs = {
        "cdp_port": source.cdp_port,
        "browser_account": source.browser_account,
        "run_id": source.run_id,
        "coarse_filter_provider": source._coarse_filter_provider,
        "sleeper": source._sleeper,
    }
    new_kwargs.update(kwargs)
    return LiepinCdpSource(*args, **new_kwargs)
