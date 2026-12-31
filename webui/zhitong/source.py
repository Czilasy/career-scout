# -*- coding: utf-8 -*-
"""智通 CDP Source 适配器（051 私有树枝）。

实现 ``JobSource`` 契约：预检登录态、页内 JSON 列表、后台标签详情与批量熔断。
平台参数与解析全部走智通私有模块；不 import BOSS/智联专属实现。
"""

from __future__ import annotations

import threading

from webui.logging_setup import get_logger
from webui.platforms import get_platform
from webui.platforms_filters import validate_filter_values
from webui.source_breaker import SourceCircuitBreaker, SourceOutcome
from webui.zhitong import filters as zt_filters
from webui.zhitong.detail_parser import merge_detail_into_job
from webui.zhitong.input_adapter import validate_zhitong_plan_item
from webui.platforms_zhitong import normalize_zhitong_job_url

logger = get_logger(__name__)

from webui.zhitong.source_support import (
    DEFAULT_PAGE_INTERVAL_SECONDS,
    DETAIL_RETRY_INTERVAL_SECONDS,
    _DETAIL_SIGNAL_MAP,
    _LIST_SIGNAL_MAP,
    _PREFLIGHT_SIGNAL_MAP,
    default_coarse_filter_provider as _default_coarse_filter_provider,
    default_detail_extra_writer as _default_detail_extra_writer,
    failed_reason as _failed_reason,
    persist_login_state,
    safe_log as _safe_log,
)

DETAIL_RETRY_LIMIT = 2


class ZhitongCdpSource:
    """智通直聘 in-process CDP source。"""

    platform: str = "zhitong"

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
        batch_detail_runner=None,
        sleeper=None,
        on_detail_extra=None,
        min_page_interval: float = DEFAULT_PAGE_INTERVAL_SECONDS,
        min_detail_interval: float = DETAIL_RETRY_INTERVAL_SECONDS,
    ):
        if cdp_port is None:
            cdp_port = get_platform("zhitong").default_cdp_port
        if not isinstance(cdp_port, int) or isinstance(cdp_port, bool) or cdp_port <= 0:
            raise ValueError("cdp_port 必须为正整数")
        account = str(browser_account or "").strip()
        expected_profile_key = f"zhitong:{account}" if account else ""
        if profile_key is not None and account and profile_key != expected_profile_key:
            raise ValueError("profile_key 必须为 'zhitong:<browser_account>'")
        self.browser_account = account
        self.cdp_port = int(cdp_port)
        self.profile_key = expected_profile_key
        self.run_id = str(run_id or "").strip()
        self.breaker = breaker or SourceCircuitBreaker()
        self.cancel_event = cancel_event or threading.Event()
        self._coarse_filter_provider = coarse_filter_provider
        self._sleeper = sleeper or self._default_sleeper
        self._on_detail_extra = on_detail_extra
        self.min_page_interval = max(0.0, float(min_page_interval))
        self.min_detail_interval = max(0.0, float(min_detail_interval))
        self._preflight_runner = preflight_runner or self._load_preflight_runner()
        self._list_runner = list_runner or self._load_list_runner()
        self._detail_runner = detail_runner or self._load_detail_runner()
        self._batch_detail_runner = batch_detail_runner or self._load_batch_detail_runner()

    @staticmethod
    def _load_preflight_runner():
        from scripts.zhitong.search import preflight

        return preflight

    def _load_list_runner(self):
        from scripts.zhitong.search import build_plan_runner
        return build_plan_runner(cancel_check=self._is_cancelled, sleeper=self._sleeper,
                                 min_page_interval=self.min_page_interval)

    @staticmethod
    def _load_detail_runner():
        from scripts.zhitong.detail import fetch_detail_via_cdp

        return fetch_detail_via_cdp

    @staticmethod
    def _load_batch_detail_runner():
        from scripts.zhitong.detail import fetch_details_batch_via_cdp

        return fetch_details_batch_via_cdp

    def _default_sleeper(self, seconds: float) -> None:
        """可中断睡眠：收到取消立即返回，不睡死长间隔。"""
        import time

        deadline = time.time() + max(0.0, float(seconds))
        while time.time() < deadline:
            if self.cancel_event.is_set():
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
            logger.debug("智通预检调用异常", exc_info=True)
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
                logger.exception("智通粗筛参数读取失败（按无筛选继续）")
                values = {}
        clean: dict[str, list[str]] = {}
        extra: dict = {}
        for key, raw in (values or {}).items() if isinstance(values, dict) else ():
            if key not in zt_filters.ZHITONG_FILTER_FIELDS:
                continue
            if key == "recruiter_activity":
                continue
            extra[key] = raw
        if extra:
            try:
                clean = validate_filter_values(
                    "zhitong",
                    schema_version=get_platform("zhitong").filter_schema.schema_version,
                    screening_fields=extra,
                )
            except ValueError:
                logger.debug("智通筛选值校验失败，逐字段过滤", exc_info=True)
                clean = self._sanitize_filter_values(extra)
        return zt_filters.to_remote_params(clean)

    @staticmethod
    def _sanitize_filter_values(values: dict) -> dict[str, list[str]]:
        schema = get_platform("zhitong").filter_schema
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
        ok, reason = validate_zhitong_plan_item(plan_item)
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
                    else f"智通计划输入校验失败: {reason}"
                ),
            )
        page_evidence: list[dict] = []

        def _page_event(event):
            if isinstance(event, dict):
                page_evidence.append(dict(event))
            if on_page_completed is not None:
                on_page_completed(event)

        runner_plan = dict(plan_item)
        runner_plan["cdp_port"] = self.cdp_port
        runner_plan["remote_params"] = self._remote_params()
        runner_plan["on_page_completed"] = _page_event
        runner_plan.setdefault("page_interval", self.min_page_interval)
        try:
            result = self._list_runner(runner_plan)
        except Exception:
            logger.exception("智通列表 runner 异常（已脱敏）")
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

        def _scope(field: str):
            # 目标页在开始前已抓满时 runner 不产生页证据，结论以顶层字段为准。
            if page_evidence:
                return page_evidence[-1].get(field)
            return result.get(field) if isinstance(result, dict) else None

        if signal == "ok":
            if jobs:
                self.breaker.record_success()
                return SourceOutcome.success(
                    jobs=list(jobs),
                    safe_log=_safe_log(
                        stage="list",
                        counts={"job_count": len(jobs), "cdp_port": self.cdp_port},
                    ),
                    input_hash=str(plan_item.get("input_hash") or ""),
                    scope_complete=_scope("scope_complete"),
                    source_exhausted=_scope("source_exhausted"),
                    stop_reason=_scope("stop_reason"),
                    page_evidence=page_evidence,
                    quality_counts=quality,
                )
            kind = "filtered_to_empty" if int(quality.get("page_raw") or 0) > 0 else "api_pos_items_empty"
            return SourceOutcome.reported_empty(
                empty_evidence={
                    "kind": kind,
                    "fixture_version": "zhitong-list-v1",
                    "marker": "zhitong_pos_items_empty",
                },
                safe_log=_safe_log(stage="list", counts={"empty_result": 1}),
                input_hash=str(plan_item.get("input_hash") or ""),
                scope_complete=_scope("scope_complete"),
                source_exhausted=_scope("source_exhausted"),
                stop_reason=_scope("stop_reason"),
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
        if str(job.get("platform") or "") != "zhitong":
            return False, "platform_mismatch"
        if not str(job.get("platform_job_id") or "").strip():
            return False, "missing_platform_job_id"
        raw_url = str(job.get("canonical_url") or job.get("source_url") or "").strip()
        if not raw_url:
            return False, "missing_canonical_url"
        if not normalize_zhitong_job_url(raw_url):
            return False, "platform_url_mismatch"
        return True, "ok"

    def _run_detail(self, job: dict, detail_output_path: str | None) -> tuple[str, dict]:
        runner_job = dict(job)
        runner_job["canonical_url"] = normalize_zhitong_job_url(
            str(job.get("canonical_url") or job.get("source_url") or "")
        )
        runner_job["cdp_port"] = self.cdp_port
        try:
            return self._detail_runner(
                runner_job, cdp_port=self.cdp_port,
                detail_output_path=detail_output_path, sleeper=self._sleeper,
            )
        except TypeError:
            return self._detail_runner(runner_job, detail_output_path=detail_output_path)

    def _detail_outcome(self, job: dict, signal: str, detail: dict) -> SourceOutcome:
        signal = str(signal or "invalid_output")
        if signal == "ok":
            merged = merge_detail_into_job(job, detail)
            merged["platform"] = "zhitong"
            merged.setdefault("platform_job_id", str(job.get("platform_job_id") or ""))
            self.breaker.record_success()
            if self._on_detail_extra is not None:
                try:
                    self._on_detail_extra(
                        "zhitong", str(merged.get("platform_job_id") or ""),
                        dict(merged.get("extra") or {}),
                    )
                except Exception:
                    logger.debug("智通详情 extra 持久化回调失败（不阻断）", exc_info=True)
            return SourceOutcome.success(
                detail=merged,
                safe_log=_safe_log(stage="detail", counts={"has_detail": 1}),
            )
        failed_code = _DETAIL_SIGNAL_MAP.get(signal, "source_invalid_output")
        if failed_code in SourceCircuitBreaker.SIGNAL_CODES:
            self.breaker.record_signal(failed_code)
        return SourceOutcome.failure(
            failed_code=failed_code,
            safe_log=_safe_log(stage="detail", failed_code=failed_code),
            failed_reason=_failed_reason(failed_code),
        )

    def fetch_detail(self, job: dict, *, detail_output_path: str | None = None) -> SourceOutcome:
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
        try:
            signal, detail = self._run_detail(job, detail_output_path)
        except Exception:
            logger.exception("智通详情 runner 异常（已脱敏）")
            return SourceOutcome.failure(
                failed_code="source_unknown_error",
                safe_log=_safe_log(stage="detail", failed_code="source_unknown_error"),
                failed_reason=_failed_reason("source_unknown_error"),
            )
        return self._detail_outcome(job, signal, detail if isinstance(detail, dict) else {})

    def _detail_with_retry(self, job: dict, detail_output_path: str | None) -> tuple[str, dict]:
        signal, detail = self._run_detail(job, detail_output_path)
        attempts = 0
        while signal in ("timeout", "unreachable") and attempts < DETAIL_RETRY_LIMIT:
            if self._is_cancelled():
                break
            attempts += 1
            self._sleeper(self.min_detail_interval)
            signal, detail = self._run_detail(job, detail_output_path)
        return signal, detail

    def fetch_details_batch(
        self, jobs: list[dict], *, detail_output_path: str | None = None,
        event_callback=None, on_item_done=None, **bounded_options,
    ) -> dict[str, SourceOutcome]:
        results: dict[str, SourceOutcome] = {}
        completed = 0

        def _notify() -> None:
            nonlocal completed
            if on_item_done is None:
                return
            completed = min(completed + 1, len(jobs))
            try:
                on_item_done(completed)
            except Exception:
                logger.debug("智通批量进度回调失败（不阻断）", exc_info=True)

        valid: list[tuple[int, str]] = []
        for index, job in enumerate(jobs):
            if not isinstance(job, dict):
                results[f"idx{index}"] = SourceOutcome.failure(
                    failed_code="source_invalid_output",
                    safe_log=_safe_log(
                        stage="batch", failed_code="source_invalid_output",
                        counts={"idx": index, "reason": "job_not_dict"},
                    ),
                )
                _notify()
                continue
            key = str(job.get("platform_job_id") or "").strip() or f"idx{index}"
            ok, reason = self._validate_detail_input(job)
            if not ok:
                results[key] = SourceOutcome.failure(
                    failed_code="source_invalid_output",
                    safe_log=_safe_log(
                        stage="batch", failed_code="source_invalid_output",
                        counts={"idx": index, "reason": reason[:24]},
                    ),
                    failed_reason=f"详情输入校验失败: {reason}",
                )
                _notify()
                continue
            valid.append((index, key))
        if not valid:
            return results
        if self._is_cancelled():
            for _index, key in valid:
                results[key] = SourceOutcome.failure(
                    failed_code="source_status_unclear",
                    safe_log=_safe_log(
                        stage="batch", failed_code="source_status_unclear",
                        counts={"cancelled": 1},
                    ),
                    failed_reason="任务已取消，详情未抓取",
                )
            return results
        if self.breaker.is_open():
            code = self.breaker.open_failure_code()
            for index, key in valid:
                results[key] = SourceOutcome.failure(
                    failed_code=code,
                    safe_log=_safe_log(
                        stage="batch", failed_code=code,
                        counts={"idx": index, "breaker_open": 1},
                    ),
                    failed_reason=_failed_reason(code),
                )
                _notify()
            return results

        gap_min = max(0.0, float(bounded_options.get("gap_min") or 0.0))
        gap_max = max(gap_min, float(bounded_options.get("gap_max") or gap_min))
        reset_every = max(1, int(bounded_options.get("reset_every") or 1))
        batch_jobs = []
        for index, _key in valid:
            runner_job = dict(jobs[index])
            runner_job["canonical_url"] = normalize_zhitong_job_url(
                str(jobs[index].get("canonical_url") or jobs[index].get("source_url") or "")
            )
            batch_jobs.append(runner_job)
        try:
            per_item = self._batch_detail_runner(
                batch_jobs,
                cdp_port=self.cdp_port,
                gap_min=gap_min,
                gap_max=gap_max,
                reset_every=reset_every,
                cancel_event=self.cancel_event,
                on_item_done=None,
                event_callback=event_callback,
                sleeper=self._sleeper,
            )
        except Exception:
            logger.exception("智通批量详情 runner 异常（已脱敏）")
            per_item = [("unreachable", {}) for _ in valid]
        wall_code = ""
        for offset, (index, key) in enumerate(valid):
            signal, detail = per_item[offset] if offset < len(per_item) else ("skipped", {})
            signal = str(signal or "invalid_output")
            if signal in ("timeout", "unreachable") and not wall_code:
                signal, detail = self._detail_with_retry(jobs[index], detail_output_path)
            if signal == "skipped":
                code = wall_code or "source_status_unclear"
                results[key] = SourceOutcome.failure(
                    failed_code=code,
                    safe_log=_safe_log(
                        stage="batch", failed_code=code,
                        counts={"idx": index, "skipped": 1},
                    ),
                    failed_reason=_failed_reason(code),
                )
                _notify()
                continue
            outcome = self._detail_outcome(
                jobs[index], signal, detail if isinstance(detail, dict) else {},
            )
            results[key] = outcome
            if not wall_code and outcome.failed_code in SourceCircuitBreaker.SIGNAL_CODES:
                wall_code = outcome.failed_code
            _notify()
        return results


#: 树干统一装配上下文（BOSS 专用）；本树枝构造器不接收，工厂收到后丢弃。
_TRUNK_ASSEMBLY_KEYS = frozenset({
    "source_class", "artifact_root", "python_executable", "in_process", "default_port",
})


def make_zhitong_cdp_source(
    store=None, *, run_id: str = "", browser_account: str = "",
    cdp_port: int | None = None, profile_key: str | None = None,
    breaker: SourceCircuitBreaker | None = None, cancel_event=None,
    coarse_filter_provider=None, **kwargs,
) -> ZhitongCdpSource:
    """工厂：注入默认粗筛读取与详情 extra 持久化，其余依赖可覆盖（测试 mock）。"""
    provider = coarse_filter_provider
    if provider is None:
        provider = _default_coarse_filter_provider(store, run_id)
    on_detail_extra = kwargs.pop("on_detail_extra", None)
    if on_detail_extra is None:
        on_detail_extra = _default_detail_extra_writer(store)
    for key in _TRUNK_ASSEMBLY_KEYS:
        kwargs.pop(key, None)
    return ZhitongCdpSource(
        cdp_port=cdp_port,
        browser_account=browser_account,
        profile_key=profile_key,
        run_id=run_id,
        breaker=breaker,
        cancel_event=cancel_event,
        coarse_filter_provider=provider,
        on_detail_extra=on_detail_extra,
        **kwargs,
    )


def clone_zhitong_source(source: ZhitongCdpSource, *args, **kwargs) -> ZhitongCdpSource:
    """账号轮询克隆：共享 provider、生成独立 breaker，避免跨账号串熔断。"""
    new_kwargs = {
        "cdp_port": source.cdp_port,
        "browser_account": source.browser_account,
        "run_id": source.run_id,
        "coarse_filter_provider": source._coarse_filter_provider,
        "on_detail_extra": source._on_detail_extra,
        "sleeper": source._sleeper,
    }
    new_kwargs.update(kwargs)
    return ZhitongCdpSource(*args, **new_kwargs)
