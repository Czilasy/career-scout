"""Spec 053 测试分层归属清单（按依赖类型划分，FR-019/FR-020，T023/T057）。

每个含 test* 方法的测试模块有且只属于 fast/mid/slow 一层；依赖标签取值固定为
browser/subprocess/socket/user_home/real_sleep/db/app。未出现在 DEPENDENCIES 中的
已登记模块依赖为空集（即快层纯单元模块）。无 test* 方法的纯夹具文件不属测试模块。
"""

from __future__ import annotations

DEPENDENCY_TAGS = (
    "browser", "subprocess", "socket", "user_home", "real_sleep", "db", "app",
)

TIER_FAST: tuple[str, ...] = (
    "tests.ai.test_ai_calls", "tests.ai.test_ai_match", "tests.ai.test_ai_platform_filters",
    "tests.ai.test_recruiter_activity", "tests.chrome_setup.test_scraper_contracts",
    "tests.source.test_source_account_isolation_v4", "tests.source.test_source_boss",
    "tests.source.test_source_zhilian", "tests.test_047_login_diagnostics",
    "tests.test_047_split_compat", "tests.test_account_round_robin", "tests.test_ai_prompts",
    "tests.test_ai_raw_log", "tests.test_ai_retry", "tests.test_behavior_takeover_contracts",
    "tests.test_boss_cdp_signals", "tests.test_boss_output", "tests.test_boss_programmatic",
    "tests.test_browser_recovery", "tests.test_candidate", "tests.test_desktop_close_bridge",
    "tests.test_desktop_shell", "tests.test_desktop_shell_wiring", "tests.test_desktop_window_state",
    "tests.test_detail_attempts_v4", "tests.test_detail_simulation",
    "tests.test_entry_coverage_matrix", "tests.test_error_registry", "tests.test_execution_config",
    "tests.test_job_fingerprint", "tests.test_job_summary", "tests.test_location_catalog",
    "tests.test_location_scope", "tests.test_logging_setup", "tests.test_logging_whitebox",
    "tests.test_login_state_cache", "tests.test_migration_backup",
    "tests.test_platform_coverage_matrix", "tests.test_platforms", "tests.test_profile_facts",
    "tests.test_public_assets", "tests.test_qiancheng_ai_adapter", "tests.test_qiancheng_boundaries",
    "tests.test_qiancheng_dedupe", "tests.test_qiancheng_filters",
    "tests.test_qiancheng_input_adapter", "tests.test_qiancheng_list_parser",
    "tests.test_qiancheng_platform", "tests.test_qiancheng_search_runner",
    "tests.test_qiancheng_source", "tests.test_qiancheng_urls", "tests.test_r2_rotation_v4",
    "tests.test_rate_limit_stop", "tests.test_recrawl_task", "tests.test_result_export",
    "tests.test_risk_signal_tiers", "tests.test_runtime_audit",
    "tests.test_scrape_block_classification", "tests.test_test_health", "tests.test_update_manifest",
    "tests.test_updater", "tests.test_url_safety", "tests.test_webui_core",
    "tests.test_whitebox_rules", "tests.test_window_controls", "tests.test_workbench",
    "tests.test_zhilian_risk_signal", "tests.test_zhitong_ai_adapter",
    "tests.test_zhitong_detail_parser", "tests.test_zhitong_detail_runner",
    "tests.test_zhitong_filters", "tests.test_zhitong_input_adapter", "tests.test_zhitong_list_parser",
    "tests.test_zhitong_platform", "tests.test_zhitong_search_runner", "tests.test_zhitong_source",
    "tests.webui_app.test_resume_account_gate",
)

TIER_MID: tuple[str, ...] = (
    "tests.ai.test_ai_domain_context", "tests.ai.test_ai_domain_recall",
    "tests.ai.test_ai_domain_repair", "tests.chrome_setup.test_chrome_setup",
    "tests.healthy_pipeline.test_pipeline_convergence_pending",
    "tests.healthy_pipeline.test_pipeline_convergence_unified",
    "tests.healthy_pipeline.test_pipeline_pause_resume",
    "tests.healthy_pipeline.test_pipeline_semantics", "tests.healthy_pipeline.test_pipeline_state",
    "tests.maintenance.test_historical_recovery", "tests.source.test_recruiter_activity_capture",
    "tests.test_047_flow_lifecycle", "tests.test_047_history_lifecycle",
    "tests.test_047_preflight_outcome", "tests.test_047_runtime_boundaries",
    "tests.test_047_track_retry", "tests.test_048_task_continue_split_compat",
    "tests.test_ai_uncertain_integrity", "tests.test_architecture_boundaries",
    "tests.test_b096_flow_api", "tests.test_b096_flow_history",
    "tests.test_b096_flow_new_round_release", "tests.test_b096_flow_service",
    "tests.test_b096_flow_store", "tests.test_b096_instance_actions", "tests.test_b096_parallel",
    "tests.test_b096_production_flow", "tests.test_browser_registry", "tests.test_bump_version",
    "tests.test_concurrency", "tests.test_cross_platform_dedupe", "tests.test_desktop_runtime",
    "tests.test_diagnostics", "tests.test_e2e_smoke", "tests.test_env_check",
    "tests.test_flow_abandon", "tests.test_flow_aggregate_history", "tests.test_flow_result_summary",
    "tests.test_flow_track_atomicity", "tests.test_flow_track_failure_closure",
    "tests.test_frozen_browser_identity", "tests.test_indexes", "tests.test_job_advice",
    "tests.test_job_feedback", "tests.test_job_feedback_api", "tests.test_latest_round",
    "tests.test_log_api", "tests.test_logging_mode", "tests.test_perf_history_summary",
    "tests.test_pipeline_exec_accounts", "tests.test_pipeline_guard",
    "tests.test_pipeline_job_identity", "tests.test_pipeline_pause_guard",
    "tests.test_pipeline_tasks_cleanup", "tests.test_platform_registry", "tests.test_process_executor",
    "tests.test_qiancheng_app_wiring", "tests.test_qiancheng_e2e", "tests.test_qiancheng_integration",
    "tests.test_qiancheng_migration", "tests.test_release_summary", "tests.test_repo_hygiene",
    "tests.test_result_feedback_backfill", "tests.test_result_history", "tests.test_result_rounds",
    "tests.test_resume", "tests.test_resume_continue", "tests.test_run_lifecycle",
    "tests.test_scrape_only", "tests.test_scrape_only_store", "tests.test_screen_flow",
    "tests.test_search_packages", "tests.test_start_bat", "tests.test_state_coverage_matrix",
    "tests.test_store_screen_resume", "tests.test_task_pause_support",
    "tests.test_task_state_elapsed_freeze", "tests.test_transient_retry",
    "tests.test_unfinished_flow_recovery", "tests.test_webui_browser", "tests.test_webui_runner",
    "tests.test_whitebox_integration", "tests.test_workbench_api", "tests.test_zhitong_app_wiring",
    "tests.test_zhitong_boundaries", "tests.test_zhitong_dedupe", "tests.test_zhitong_integration",
    "tests.test_zhitong_migration", "tests.tuning.test_tuning_funnel",
    "tests.tuning.test_tuning_manifest", "tests.tuning.test_tuning_state",
    "tests.webui_app.test_profile_isolation_contracts", "tests.webui_app.test_webui_app_core",
    "tests.webui_app.test_webui_app_platform", "tests.webui_app.test_webui_app_runtime",
    "tests.webui_app.test_webui_app_semantics", "tests.webui_app.test_webui_app_taskrun",
    "tests.webui_app.test_webui_app_tuning", "tests.webui_store.test_store_domains",
    "tests.webui_store.test_store_migrations", "tests.webui_store.test_store_whitebox",
)

TIER_SLOW: tuple[str, ...] = (
    "tests.test_detail_scrape_finalize", "tests.test_inprocess_execution",
)

TIERS: dict[str, tuple[str, ...]] = {
    "fast": TIER_FAST, "mid": TIER_MID, "slow": TIER_SLOW,
}

#: 非空依赖标签（fast 层依赖恒为空；仅含 db/app 的模块均在 mid；real_timeout 保留在 slow）。
DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "tests.ai.test_ai_domain_context": ('db',), "tests.ai.test_ai_domain_recall": ('db',),
    "tests.ai.test_ai_domain_repair": ('db',), "tests.chrome_setup.test_chrome_setup": ('subprocess',),
    "tests.healthy_pipeline.test_pipeline_convergence_pending": ('db', 'app'),
    "tests.healthy_pipeline.test_pipeline_convergence_unified": ('db', 'app'),
    "tests.healthy_pipeline.test_pipeline_pause_resume": ('db', 'app'),
    "tests.healthy_pipeline.test_pipeline_semantics": ('db', 'app'),
    "tests.healthy_pipeline.test_pipeline_state": ('real_sleep', 'db', 'app'),
    "tests.maintenance.test_historical_recovery": ('db',), "tests.source.test_recruiter_activity_capture": ('db',),
    "tests.test_047_flow_lifecycle": ('db', 'app'), "tests.test_047_history_lifecycle": ('db',),
    "tests.test_047_preflight_outcome": ('db',), "tests.test_047_runtime_boundaries": ('db',),
    "tests.test_047_track_retry": ('db', 'app'), "tests.test_048_task_continue_split_compat": ('db', 'app'),
    "tests.test_ai_uncertain_integrity": ('real_sleep', 'db', 'app'),
    "tests.test_architecture_boundaries": ('subprocess', 'db'), "tests.test_b096_flow_api": ('db', 'app'),
    "tests.test_b096_flow_history": ('db', 'app'), "tests.test_b096_flow_new_round_release": ('db', 'app'),
    "tests.test_b096_flow_service": ('db', 'app'), "tests.test_b096_flow_store": ('db',),
    "tests.test_b096_instance_actions": ('db', 'app'), "tests.test_b096_parallel": ('app',),
    "tests.test_b096_production_flow": ('db', 'app'), "tests.test_browser_registry": ('app',),
    "tests.test_bump_version": ('subprocess',), "tests.test_concurrency": ('db',),
    "tests.test_cross_platform_dedupe": ('db', 'app'), "tests.test_desktop_runtime": ('socket',),
    "tests.test_detail_scrape_finalize": ('real_sleep',), "tests.test_diagnostics": ('db', 'app'),
    "tests.test_e2e_smoke": ('db', 'app'), "tests.test_env_check": ('app',),
    "tests.test_flow_abandon": ('db', 'app'), "tests.test_flow_aggregate_history": ('db', 'app'),
    "tests.test_flow_result_summary": ('db',), "tests.test_flow_track_atomicity": ('db', 'app'),
    "tests.test_flow_track_failure_closure": ('db', 'app'), "tests.test_frozen_browser_identity": ('app',),
    "tests.test_indexes": ('db',), "tests.test_inprocess_execution": ('real_sleep', 'db', 'app'),
    "tests.test_job_advice": ('db',), "tests.test_job_feedback": ('db',),
    "tests.test_job_feedback_api": ('db', 'app'), "tests.test_latest_round": ('db', 'app'),
    "tests.test_log_api": ('db', 'app'), "tests.test_logging_mode": ('app',),
    "tests.test_perf_history_summary": ('db', 'app'), "tests.test_pipeline_exec_accounts": ('db',),
    "tests.test_pipeline_guard": ('db',), "tests.test_pipeline_job_identity": ('db',),
    "tests.test_pipeline_pause_guard": ('app',), "tests.test_pipeline_tasks_cleanup": ('app',),
    "tests.test_platform_registry": ('subprocess',), "tests.test_process_executor": ('subprocess',),
    "tests.test_qiancheng_app_wiring": ('app',), "tests.test_qiancheng_e2e": ('app',),
    "tests.test_qiancheng_integration": ('app',), "tests.test_qiancheng_migration": ('db',),
    "tests.test_release_summary": ('subprocess',), "tests.test_repo_hygiene": ('subprocess', 'user_home'),
    "tests.test_result_feedback_backfill": ('db', 'app'), "tests.test_result_history": ('db', 'app'),
    "tests.test_result_rounds": ('db', 'app'), "tests.test_resume": ('db',),
    "tests.test_resume_continue": ('db', 'app'), "tests.test_run_lifecycle": ('db', 'app'),
    "tests.test_scrape_only": ('db', 'app'), "tests.test_scrape_only_store": ('db',),
    "tests.test_screen_flow": ('db',), "tests.test_search_packages": ('db', 'app'),
    "tests.test_start_bat": ('subprocess', 'socket'), "tests.test_state_coverage_matrix": ('db',),
    "tests.test_store_screen_resume": ('db',), "tests.test_task_pause_support": ('db',),
    "tests.test_task_state_elapsed_freeze": ('db', 'app'), "tests.test_transient_retry": ('db',),
    "tests.test_unfinished_flow_recovery": ('db', 'app'), "tests.test_webui_browser": ('app',),
    "tests.test_webui_runner": ('db', 'app'), "tests.test_whitebox_integration": ('db',),
    "tests.test_workbench_api": ('db', 'app'), "tests.test_zhitong_app_wiring": ('db', 'app'),
    "tests.test_zhitong_boundaries": ('subprocess',), "tests.test_zhitong_dedupe": ('db',),
    "tests.test_zhitong_integration": ('db', 'app'), "tests.test_zhitong_migration": ('db',),
    "tests.tuning.test_tuning_funnel": ('db', 'app'), "tests.tuning.test_tuning_manifest": ('db', 'app'),
    "tests.tuning.test_tuning_state": ('db', 'app'),
    "tests.webui_app.test_profile_isolation_contracts": ('db', 'app'),
    "tests.webui_app.test_webui_app_core": ('db', 'app'), "tests.webui_app.test_webui_app_platform": ('db', 'app'),
    "tests.webui_app.test_webui_app_runtime": ('db', 'app'),
    "tests.webui_app.test_webui_app_semantics": ('db', 'app'),
    "tests.webui_app.test_webui_app_taskrun": ('db', 'app'),
    "tests.webui_app.test_webui_app_tuning": ('db', 'app'), "tests.webui_store.test_store_domains": ('db',),
    "tests.webui_store.test_store_migrations": ('db',), "tests.webui_store.test_store_whitebox": ('db',),
}


def tier_of(module: str) -> str | None:
    for tier, names in TIERS.items():
        if module in names:
            return tier
    return None
