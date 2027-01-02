"""Spec 053 全部基线与棘轮的唯一存放处（data-model 第 4 节，T007/T034/T054）。

规则：所有基线只许减少、不许增大；增长即由对应卫生/边界/健康守卫判红。
本文件不存放 AuditEntry 正本（审计正本在 specs/053-test-suite-and-cicd-overhaul/ 报告文件）。
"""

from __future__ import annotations

#: 树干平台名棘轮扫描的冻结 token 名单（独立冻结，绝不从 PLATFORM_SPECS 派生）。
TRUNK_PLATFORM_TOKENS: tuple[str, ...] = ('boss', 'zhilian', 'zhitong', 'qiancheng', 'liepin')

#: 合法承载平台名的装配注册点/平台注册叶子模块，不计入树干扫描。
TRUNK_RATCHET_EXCLUDED_FILES: tuple[str, ...] = (
    "webui/platform_specs.py",
    "webui/platforms_boss.py",
    "webui/platforms_zhilian.py",
    "webui/platforms_zhitong.py",
    "webui/platforms_qiancheng.py",
    "webui/platforms_liepin.py",
)

#: 树干逐文件平台名命中基线（key 为仓库相对 posix 路径，value 为命中次数）。
#: 逐文件比较而非只比总数，确保把平台名挪到原本干净的树干文件也会变红。
TRUNK_PLATFORM_TOKEN_COUNTS: dict[str, int] = {
    "webui/account_round_robin.py": 4, "webui/account_round_robin_observability.py": 1,
    "webui/account_round_robin_sources.py": 5, "webui/ai.py": 2, "webui/ai_client.py": 2,
    "webui/ai_filters.py": 12, "webui/ai_platform_adapter.py": 33, "webui/ai_resume.py": 2,
    "webui/ai_screen_api.py": 1, "webui/app.py": 7, "webui/app_support.py": 2,
    "webui/browser_registry_api.py": 2, "webui/browser_support.py": 6, "webui/core.py": 25,
    "webui/core_api.py": 39, "webui/cross_platform_dedupe.py": 1, "webui/ensure_frontend_sync.py": 2,
    "webui/exec_search_api.py": 2, "webui/exec_search_resume.py": 2, "webui/exec_search_scope.py": 1,
    "webui/execution_config.py": 5, "webui/flow_ai_coordinator.py": 1, "webui/flow_preflight_recovery.py": 1,
    "webui/flow_task_coordinator.py": 1, "webui/frozen_browser_identity.py": 20,
    "webui/job_fingerprint.py": 1, "webui/latest_round.py": 1, "webui/location_api.py": 2,
    "webui/location_catalog.py": 41, "webui/location_scope.py": 5, "webui/logging_setup.py": 1,
    "webui/pipeline_context.py": 2, "webui/pipeline_exec.py": 2, "webui/pipeline_exec_accounts.py": 3,
    "webui/pipeline_exec_chrome.py": 27, "webui/pipeline_exec_filters.py": 12,
    "webui/pipeline_exec_search.py": 2, "webui/pipeline_job_identity.py": 1,
    "webui/pipeline_jobs_api.py": 10, "webui/platform_input_adapter.py": 26, "webui/platforms.py": 66,
    "webui/platforms_checks.py": 30, "webui/platforms_filters.py": 2, "webui/platforms_schema.py": 5,
    "webui/platforms_urls.py": 22, "webui/qiancheng_migration.py": 4, "webui/r2_rotation_session.py": 4,
    "webui/recruiter_activity.py": 8, "webui/result_rounds.py": 2, "webui/results_api.py": 4,
    "webui/resume_fields_api.py": 1, "webui/resume_identity.py": 20, "webui/settings_api.py": 18,
    "webui/source.py": 26, "webui/source_boss_cdp.py": 32, "webui/source_boss_cdp_detail.py": 5,
    "webui/source_boss_cdp_inprocess.py": 14, "webui/source_boss_detail_events.py": 1,
    "webui/source_boss_helpers.py": 11, "webui/source_breaker.py": 2, "webui/source_factories.py": 4,
    "webui/source_fake.py": 2, "webui/source_zhilian_cdp.py": 78, "webui/source_zhilian_defaults.py": 16,
    "webui/source_zhilian_runtime_adapter.py": 5, "webui/store_flow_legacy.py": 2,
    "webui/store_job_catalog.py": 2, "webui/store_migrations_v1.py": 4, "webui/store_migrations_v10.py": 3,
    "webui/store_migrations_v11.py": 3,
    "webui/store_migrations_v4.py": 11, "webui/store_migrations_v7.py": 4, "webui/store_migrations_v9.py": 2,
    "webui/store_pipeline_results.py": 4, "webui/store_runs.py": 3, "webui/store_scrape_only_mixin.py": 4,
    "webui/store_scrape_runs.py": 1, "webui/store_tuning_experiments.py": 3, "webui/task_continue_api.py": 1,
    "webui/task_continue_finish.py": 1, "webui/task_continue_results.py": 1,
    "webui/task_runner_support.py": 6, "webui/task_runners.py": 16, "webui/task_status.py": 1,
    "webui/tuning_events.py": 2, "webui/tuning_experiments.py": 1, "webui/tuning_quality.py": 1,
    "webui/tuning_rounds.py": 7, "webui/workbench.py": 5, "webui/workbench_runner.py": 11,
    "webui/zhitong_migration.py": 15,
}

#: test_qiancheng_boundaries 冻结的「新平台 token」名单（纳入基线，不做注册表派生）。
NEW_PLATFORM_TOKENS: tuple[str, ...] = ("zhitong", "qiancheng", "智通", "前程", "liepin", "猎聘")

#: Python 800 / Vue 1200 红线实测确实超线的文件与当前行数（只降不升；排除 tests/**）。
OVERSIZED_FILES: dict[str, int] = {
    "packaging/desktop.py": 931, "scripts/maintenance/historical_recovery.py": 1161,
    "webui/pipeline_exec_details.py": 826, "webui/runners/recrawl_task.py": 807, "webui/updater.py": 877,
}

#: 处置完成后保留的装饰器式平台跳过数（FR-011/T037/T054：test_window_controls 4 处类装饰器）。
PLATFORM_SKIP_COUNT: int = 4

#: 保留在 slow 层的真实超时用例（FR-017，恰好 3 处），元素为 (模块, 用例标识, 理由)。
REAL_TIMEOUT_KEPT_TESTS: tuple[tuple[str, str, str], ...] = (
    ("tests.test_inprocess_execution", "tests.test_inprocess_execution.TaskRunnerInProcessTests.test_in_process_timeout_maps_to_process_timeout", "验证 TaskRunner in-process 硬超时（0.3s）在不响应取消的 worker 下持久化 failed/process_timeout"),
    ("tests.test_inprocess_execution", "tests.test_inprocess_execution.BossCdpSourceInProcessTests.test_timeout_raises_timeout_expired", "验证 BossCdpSource._run_in_process 超时抛 subprocess.TimeoutExpired 对外契约"),
    ("tests.test_detail_scrape_finalize", "tests.test_detail_scrape_finalize.DetailScrapeFinalizeRegressionTests.test_finalize_timeout_records_without_raising", "验证详情收尾超时（finalize_timeout=1.5s）下 worker 未退出仍记录超时且不抛异常"),
)

#: 四类测试自身守卫冻结基线：category -> {"file::func::kind": count}（多重集只降不升）。
TEST_HEALTH_BASELINES: dict[str, dict[str, int]] = {
    "orphan": {},
    "always_skipped": {},
    "hollow_assertion": {
        'ai/test_ai_domain_context::ResumeCompatibilityTests.test_explicit_resume_of_same_version_and_semantics_is_allowed::hollow:no_assert': 1,
        'ai/test_ai_domain_context::ResumeCompatibilityTests.test_missing_resume_target_is_not_invented::hollow:no_assert': 1,
        'ai/test_ai_domain_context::ResumeCompatibilityTests.test_no_domain_selection_keeps_existing_resume_path::hollow:no_assert': 1,
        'ai/test_ai_domain_repair::DomainRepairTests.test_damaged_snapshot_closes_task_run_track_and_releases_claim::hollow:no_assert': 1,
        'ai/test_ai_domain_repair::DomainRepairTests.test_failure_audit_error_cannot_prevent_durable_snapshot_closure::hollow:no_assert': 1,
        'source/test_source_boss::BossCdpSourceInProcessTests.test_programmatic_run_resets_counter_between_runs::hollow:no_assert': 1,
        'source/test_source_zhilian::ZhilianCdpSourcePreflightLogSafetyTests.test_preflight_success_log_is_safe::hollow:no_assert': 1,
        'source/test_source_zhilian::ZhilianScrapeDetailsBatchTests.test_safe_print_survives_console_encoding_failure::hollow:no_assert': 1,
        'test_architecture_boundaries::B096V2StructuralGuardTests.test_no_changes_outside_historical_delivery_boundary::hollow:no_assert': 1,
        'test_b096_instance_actions::InstanceActionTests.test_ai_resume_preserves_fresh_rejection_reason::hollow:no_assert': 1,
        'test_b096_instance_actions::InstanceActionTests.test_cold_paused_ai_can_stop_without_a_live_worker::hollow:no_assert': 1,
        'test_b096_instance_actions::InstanceActionTests.test_cold_paused_scrape_can_stop_without_a_live_worker::hollow:no_assert': 1,
        'test_b096_instance_actions::InstanceActionTests.test_scrape_resume_preserves_fresh_rejection_reason::hollow:no_assert': 1, 'test_boss_programmatic::PollCallbackTests.test_on_poll_none_does_not_raise::hollow:no_assert': 1,
        'test_browser_registry::EffectiveDataDirTests.test_same_input_same_output::hollow:self_cmp': 1, 'test_desktop_runtime::PickFreePortTests.test_repeated_calls_all_bindable::hollow:no_assert': 1,
        'test_desktop_shell::CancelRunningTasksTests.test_handles_missing_runners::hollow:no_assert': 1, 'test_desktop_shell::CancelRunningTasksTests.test_handles_none_app::hollow:no_assert': 1,
        'test_desktop_shell::CancelRunningTasksTests.test_handles_runner_without_cancel_events::hollow:no_assert': 1, 'test_pipeline_exec_accounts::RateLimitedPersistenceTests.test_unknown_account_silently_ignored::hollow:no_assert': 1,
        'test_pipeline_tasks_cleanup::PipelineTasksCleanupTests.test_cleanup_nonexistent_task_no_error::hollow:no_assert': 1, 'test_platforms::LoginSpaceIsolationTests.test_derive_zhilian_profile_dir_deterministic::hollow:self_cmp': 1,
        'test_release_summary::ReleaseSummaryLengthGateTests.test_reasonable_items_pass_the_gate::hollow:no_assert': 1, 'test_resume::SizeValidationTests.test_accepts_at_limit::hollow:no_assert': 1,
        'test_search_packages::SearchPackageUnusableTests.test_corrupt_json_is_unusable::hollow:no_assert': 1, 'test_search_packages::SearchPackageUnusableTests.test_missing_required_field_is_unusable::hollow:no_assert': 1,
        'test_search_packages::SearchPackageUnusableTests.test_unknown_payload_version_is_unusable::hollow:no_assert': 1, 'test_search_packages::SearchPackageUnusableTests.test_wrong_type_is_unusable::hollow:no_assert': 1,
        'test_search_packages::SearchPackageV2ConditionSnapshotTests.test_stored_corrupt_or_invalid_v2_snapshot_is_unusable::hollow:no_assert': 1,
        'test_webui_runner::TaskRunnerTests.test_validate_artifacts_accepts_legitimate_empty_result::hollow:no_assert': 1,
        'tuning/test_tuning_funnel::TuningDisabledPlatformGuardTests.test_boss_enabled_for_new_source_rounds::hollow:no_assert': 1,
        'tuning/test_tuning_funnel::TuningRoughFineSourceInheritanceTests.test_validate_fine_source_accepts_detail_artifact::hollow:no_assert': 1,
        'tuning/test_tuning_funnel::TuningRoughFineSourceInheritanceTests.test_validate_rough_source_accepts_list_artifact::hollow:no_assert': 1,
        'tuning/test_tuning_funnel::TuningStageKindGuardTests.test_validate_source_artifact_kind_accepts_list_and_detail::hollow:no_assert': 1,
        'tuning/test_tuning_funnel::TuningStageKindGuardTests.test_validate_stage_kind_accepts_all_five::hollow:no_assert': 1,
        'tuning/test_tuning_manifest::ManifestReportValidationTests.test_detail_manifest_accepts_exact_confirmed_list_artifact::hollow:no_assert': 1,
        'tuning/test_tuning_state::ExperimentConfigIsolationTests.test_cancel_experiment_preserves_user_config::hollow:no_assert': 1,
        'tuning/test_tuning_state::ExperimentConfigIsolationTests.test_fail_experiment_preserves_user_config::hollow:no_assert': 1,
        'tuning/test_tuning_state::ExperimentConfigIsolationTests.test_recover_experiment_preserves_user_config::hollow:no_assert': 1,
        'webui_app/test_resume_account_gate::AccountSwitchAuditTests.test_log_line_none_task_noop::hollow:no_assert': 1,
        'webui_store/test_store_domains::ExperimentConfigIsolationStoreTests.test_cancel_tuning_experiment_does_not_touch_user_config::hollow:no_assert': 1,
        'webui_store/test_store_domains::ExperimentConfigIsolationStoreTests.test_fail_tuning_experiment_does_not_touch_user_config::hollow:no_assert': 1,
        'webui_store/test_store_domains::ExperimentConfigIsolationStoreTests.test_recover_tuning_experiment_does_not_touch_user_config::hollow:no_assert': 1,
    },
    "no_timeout_calls": {
        'test_architecture_boundaries::B096V2StructuralGuardTests._committed_chain_changes::nt:subprocess': 1, 'test_b096_flow_api::B096PreflightFlowActionTests.test_stop_and_submission_claim_race_has_one_winner._claim::nt:wait': 1,
        'test_b096_flow_api::B096PreflightFlowActionTests.test_stop_and_submission_claim_race_has_one_winner._stop::nt:wait': 1,
        'test_concurrency::AppendLogConcurrentTests.test_two_threads_append_100_lines_each_no_integrity_error.worker::nt:wait': 1,
        'test_concurrency::AppendLogConcurrentTests.test_two_threads_append_100_lines_each_no_integrity_error::nt:join': 2,
        'test_concurrency::LinkProfileJobConcurrentTests.test_two_threads_link_same_profile_job_only_one_row.worker::nt:wait': 1,
        'test_concurrency::LinkProfileJobConcurrentTests.test_two_threads_link_same_profile_job_only_one_row::nt:join': 2, 'test_concurrency::SaveJobConcurrentTests.test_two_threads_save_same_canonical_url_only_one_row.worker::nt:wait': 1,
        'test_concurrency::SaveJobConcurrentTests.test_two_threads_save_same_canonical_url_only_one_row::nt:join': 2, 'test_inprocess_execution::ThreadAwareStdoutTests.test_capture_collects_only_task_thread::nt:join': 1,
        'test_inprocess_execution::ThreadAwareStdoutTests.test_other_thread_output_forwards_to_fallback::nt:join': 1,
        'test_release_summary::ReleaseSummaryLengthGateTests.test_direct_script_entry_can_load_project_modules::nt:subprocess': 1, 'test_repo_hygiene::RepoHygieneTests.test_hooks_path_is_enabled::nt:subprocess': 1,
        'test_repo_hygiene::_git::nt:subprocess': 1, 'test_repo_hygiene::_is_ignored::nt:subprocess': 1, 'test_task_pause_support::StopModePriorityTests.test_concurrent_pause_and_terminal_stop_never_leaves_pause._request::nt:wait': 1,
        'test_zhitong_boundaries::ZhitongLineAndHygieneTest.test_blacklisted_heavy_files_not_touched_since_baseline::nt:subprocess': 1,
    },
}

#: 树干私有码值报告项：平台 -> 私有 token 列表；白名单用于收敛同形误报。
TRUNK_PRIVATE_CODE_TOKENS: dict[str, tuple[str, ...]] = {
    "boss": ("zhipin.com",),
    "zhilian": ("zhaopin.com",),
    "zhitong": ("zhitong", "jobDescribe"),
    "qiancheng": ("51job", "jobDescribe", "isPromotion"),
    "liepin": ("liepin.com", "jobCardList", "compStage"),
}
PRIVATE_CODE_WHITELIST: tuple[str, ...] = (
    "platform_specs.py",
)

#: 报告项技术债登记（先天不满足的报告维度及原因说明）。
PLATFORM_REPORT_DEBT: tuple[str, ...] = (
    "部分平台城市码快照缺少 source/verified_at 来源字段（维度⑨报告项登记，产品数据快照不在 A 部分修改范围）",
    "boss/zhilian 无独立筛选字典 JSON 快照，前端筛选标签一致性仅按 schema 结构报告（维度⑫报告项）",
    "树干存在平台私有域名/私有字段 token 存量，报告项按白名单收敛误报后只报告不阻断（维度⑮）",
)
